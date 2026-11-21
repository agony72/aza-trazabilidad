"""
Agente de planta: envía al servidor los resultados de la cámara.

Se instala en el PC de la planta, al lado de APP-AZA, sin cambiar nada de ese
programa. Solo usa la biblioteca estándar de Python.

Flujo:
1. Cada resultado se guarda primero en una cola local SQLite (nada se pierde si cae la red).
2. Un ciclo de envío los despacha en orden cronológico a la interfaz de ingesta.
3. Ante un corte de red o un error del servidor reintenta con espera creciente.
4. El servidor reconoce los reenvíos por gatillo y fecha: reenviar nunca duplica.
5. Cada 30 segundos informa al servidor cuántos resultados tiene pendientes.

Modos:
  python agente.py simular --intervalo 8        genera resultados simulados
  python agente.py vigilar --carpeta RUTA       lee las carpetas Trigger_* del sistema de captura
  python agente.py estado                        muestra la cola local
  python agente.py reencolar --lote CODIGO       devuelve a la cola lo apartado, con el lote corregido

Configuración por variables de entorno o archivo .env junto a este script
(ver .env.example). La clave de servicio nunca se escribe en el código.
"""

import argparse
import contextlib
import json
import logging
import math
import os
import random
import re
import sqlite3
import ssl
import struct
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
import zlib
from datetime import UTC, datetime
from pathlib import Path

VERSION = "1.0.0"
AQUI = Path(__file__).resolve().parent
PATRON_GATILLO = re.compile(r"^Trigger_(\d+)_(\d{8})_(\d{6})$")

log = logging.getLogger("agente")

# Rechazos del servidor que se deben a la configuración del equipo, no al dato:
# se apartan para no trabar la cola y se recuperan con "reencolar" al corregirla.
CODIGOS_CONFIGURACION = {"lote_no_registrado", "lote_cerrado", "receta_no_corresponde", "sin_lote_en_curso"}


def hora_local(momento: datetime | None = None) -> datetime:
    """
    Hora con el huso del equipo. Usa la zona horaria del sistema operativo (el PC de
    la planta usa Linux), que aplica el cambio entre horario de invierno (UTC-4) y de
    verano (UTC-3) de Chile; un desfase fijo correría las horas en una hora la mitad
    del año.
    """
    return (momento or datetime.now()).astimezone()


# Configuración


def cargar_env(ruta: Path) -> None:
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#") and "=" in linea:
            clave, valor = linea.split("=", 1)
            valor = valor.strip()
            # Se aceptan valores entre comillas (CLAVE="valor"), como en otros archivos .env.
            if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
                valor = valor[1:-1]
            os.environ.setdefault(clave.strip(), valor)


class Config:
    def __init__(self):
        cargar_env(AQUI / ".env")
        self.api = os.environ.get("AZA_API_URL", "http://127.0.0.1:8000/api/v1").rstrip("/")
        self.clave = os.environ.get("AZA_CLAVE_SERVICIO", "")
        self.cola = Path(os.environ.get("AZA_COLA", AQUI / "cola_local.sqlite3"))
        self.capacidad = int(os.environ.get("AZA_CAPACIDAD_COLA", "5000"))
        self.lote = os.environ.get("AZA_LOTE", "")
        self.operador = os.environ.get("AZA_OPERADOR", "")
        self.ca = os.environ.get("AZA_CA_CERT", "")
        if not self.clave:
            sys.exit("Falta AZA_CLAVE_SERVICIO. Emítala en Administración > Equipos de captura.")
        # Solo HTTPS, o HTTP hacia el propio equipo en pruebas: nunca file:// ni otros esquemas.
        if not (self.api.startswith("https://") or re.match(r"^http://(127\.0\.0\.1|localhost)(:\d+)?/", self.api)):
            sys.exit("AZA_API_URL debe usar HTTPS (se admite http:// solo hacia localhost).")


# Cola local


class Cola:
    def __init__(self, ruta: Path, capacidad: int):
        self.capacidad = capacidad
        self.db = sqlite3.connect(ruta)
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS pendientes (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   fecha_hora TEXT NOT NULL,
                   gatillo INTEGER NOT NULL,
                   datos TEXT NOT NULL,
                   imagen TEXT,
                   intentos INTEGER NOT NULL DEFAULT 0,
                   UNIQUE (gatillo, fecha_hora))"""
        )
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS rechazados (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   fecha_hora TEXT, gatillo INTEGER, datos TEXT, motivo TEXT, rechazado_en TEXT,
                   imagen TEXT)"""
        )
        # Carpetas de ráfaga ya leídas: sobrevive a un reinicio del equipo, así que
        # nada se vuelve a enviar ni se asocia a un lote equivocado.
        self.db.execute("CREATE TABLE IF NOT EXISTS procesados (carpeta TEXT PRIMARY KEY, procesado_en TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT)")
        with contextlib.suppress(sqlite3.OperationalError):  # la columna ya existe
            self.db.execute("ALTER TABLE rechazados ADD COLUMN imagen TEXT")
        self.db.commit()

    def tamano(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM pendientes").fetchone()[0]

    def encolar(self, datos: dict, imagen: str | None = None) -> bool:
        tamano = self.tamano()
        if tamano >= self.capacidad:
            log.error(
                "Cola local llena: contacte a soporte (%s de %s)",
                tamano,
                self.capacidad,
            )
            return False
        if tamano >= 0.8 * self.capacidad:
            log.warning(
                "La cola local supera el 80 %% de su capacidad (%s de %s)",
                tamano,
                self.capacidad,
            )
        self.db.execute(
            "INSERT OR IGNORE INTO pendientes (fecha_hora, gatillo, datos, imagen) VALUES (?, ?, ?, ?)",
            (datos["fecha_hora"], datos["numero_gatillo"], json.dumps(datos), imagen),
        )
        self.db.commit()
        return True

    def siguiente(self):
        return self.db.execute(
            # julianday() lleva la fecha a UTC: al pasar de -03:00 a -04:00 el texto ya no sirve para ordenar.
            "SELECT id, datos, imagen, intentos FROM pendientes ORDER BY julianday(fecha_hora), gatillo LIMIT 1"
        ).fetchone()

    def confirmar(self, ident: int) -> None:
        self.db.execute("DELETE FROM pendientes WHERE id = ?", (ident,))
        self.db.commit()

    def reintentar(self, ident: int) -> None:
        self.db.execute("UPDATE pendientes SET intentos = intentos + 1 WHERE id = ?", (ident,))
        self.db.commit()

    def apartar(self, ident: int, motivo: str) -> None:
        """Un resultado que el servidor rechaza no se reintenta para siempre: se aparta sin perderlo."""
        fila = self.db.execute(
            "SELECT fecha_hora, gatillo, datos, imagen FROM pendientes WHERE id = ?",
            (ident,),
        ).fetchone()
        if fila:
            self.db.execute(
                "INSERT INTO rechazados (fecha_hora, gatillo, datos, imagen, motivo, rechazado_en)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (*fila, motivo, datetime.now(UTC).isoformat()),
            )
            self.confirmar(ident)

    def apartados(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM rechazados").fetchone()[0]

    def reencolar(self, lote: str | None = None) -> int:
        """Devuelve a la cola lo apartado; con `lote`, corrige el lote que traían."""
        devueltos = 0
        filas = self.db.execute("SELECT id, datos, imagen FROM rechazados WHERE datos IS NOT NULL").fetchall()
        for ident, texto, imagen in filas:
            datos = json.loads(texto)
            if lote:
                datos["codigo_lote"] = lote
            self.db.execute(
                "INSERT OR IGNORE INTO pendientes (fecha_hora, gatillo, datos, imagen) VALUES (?, ?, ?, ?)",
                (
                    datos["fecha_hora"],
                    datos["numero_gatillo"],
                    json.dumps(datos),
                    imagen,
                ),
            )
            self.db.execute("DELETE FROM rechazados WHERE id = ?", (ident,))
            devueltos += 1
        self.db.commit()
        return devueltos

    def procesados(self) -> set[str]:
        return {fila[0] for fila in self.db.execute("SELECT carpeta FROM procesados")}

    def marcar_procesado(self, carpeta: str) -> None:
        self.db.execute(
            "INSERT OR IGNORE INTO procesados (carpeta, procesado_en) VALUES (?, ?)",
            (carpeta, datetime.now(UTC).isoformat()),
        )
        self.db.commit()

    def registrar_ilegible(self, carpeta: str, motivo: str) -> None:
        self.db.execute(
            "INSERT INTO rechazados (fecha_hora, gatillo, datos, motivo, rechazado_en) VALUES (?, ?, NULL, ?, ?)",
            (carpeta, None, motivo, datetime.now(UTC).isoformat()),
        )
        self.db.commit()

    def ajuste(self, clave: str) -> str | None:
        fila = self.db.execute("SELECT valor FROM ajustes WHERE clave = ?", (clave,)).fetchone()
        return fila[0] if fila else None

    def fijar_ajuste(self, clave: str, valor: str) -> str:
        self.db.execute(
            "INSERT OR REPLACE INTO ajustes (clave, valor) VALUES (?, ?)",
            (clave, valor),
        )
        self.db.commit()
        return valor


# Cliente HTTP


class ErrorTransitorio(Exception):
    """Corte de red, servidor caído o límite de tasa: se reintenta más tarde."""


class ErrorPermanente(Exception):
    """El servidor rechazó el dato: reintentarlo no cambiará la respuesta."""

    def __init__(self, mensaje: str, codigo: str = ""):
        super().__init__(mensaje)
        self.codigo = codigo


class Cliente:
    def __init__(self, config: Config):
        self.config = config
        self.contexto = ssl.create_default_context(cafile=config.ca or None)

    def enviar_solicitud(self, metodo: str, ruta: str, cuerpo: bytes | None, tipo: str | None) -> tuple[int, dict]:
        cabeceras = {
            "Authorization": f"ClaveServicio {self.config.clave}",
            "Accept": "application/json",
            "User-Agent": f"agente-planta-aza/{VERSION}",
        }
        if tipo:
            cabeceras["Content-Type"] = tipo
        # El esquema de la URL se validó en Config: solo https:// o http:// local.
        solicitud = urllib.request.Request(  # noqa: S310
            f"{self.config.api}{ruta}", data=cuerpo, headers=cabeceras, method=metodo
        )
        try:
            with urllib.request.urlopen(solicitud, timeout=10, context=self.contexto) as respuesta:  # noqa: S310
                texto = respuesta.read().decode() or "{}"
                return respuesta.status, json.loads(texto)
        except urllib.error.HTTPError as error:
            texto = error.read().decode(errors="replace")
            try:
                datos = json.loads(texto)
            except ValueError:
                datos = {"detalle": texto[:200]}
            if error.code in (408, 425, 429) or error.code >= 500:
                raise ErrorTransitorio(f"HTTP {error.code}: {datos.get('detalle')}") from error
            if error.code == 401:
                # Credencial inválida o revocada: no se descarta nada, se espera una clave nueva.
                raise ErrorTransitorio("Credencial de servicio no válida o revocada") from error
            raise ErrorPermanente(datos.get("detalle", f"HTTP {error.code}"), datos.get("codigo", "")) from error
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as error:
            raise ErrorTransitorio(f"Sin conexión: {error}") from error

    def json(self, metodo: str, ruta: str, datos: dict | None = None) -> tuple[int, dict]:
        cuerpo = json.dumps(datos).encode() if datos is not None else None
        return self.enviar_solicitud(metodo, ruta, cuerpo, "application/json" if cuerpo else None)

    def subir_imagen(self, inspeccion_id: int, ruta_imagen: str) -> None:
        contenido = Path(ruta_imagen).read_bytes()
        frontera = uuid.uuid4().hex
        cuerpo = (
            (
                f'--{frontera}\r\nContent-Disposition: form-data; name="imagen"; filename="resultado_analisis.png"\r\n'
                f"Content-Type: image/png\r\n\r\n"
            ).encode()
            + contenido
            + f"\r\n--{frontera}--\r\n".encode()
        )
        try:
            self.enviar_solicitud(
                "POST",
                f"/ingesta/inspecciones/{inspeccion_id}/evidencia/",
                cuerpo,
                f"multipart/form-data; boundary={frontera}",
            )
        except ErrorPermanente as error:
            # Evidencia ya registrada en un reenvío previo: no es un error.
            log.info("Evidencia de la inspección %s no registrada: %s", inspeccion_id, error)


# Ciclo de envío


class Despachador:
    ESPERA_MAXIMA = 60

    def __init__(self, cola: Cola, cliente: Cliente):
        self.cola = cola
        self.cliente = cliente
        self.espera = 1.0
        self.reintentar_en = 0.0
        self.ultimo_latido = 0.0

    def ciclo(self) -> None:
        """Envía todo lo pendiente que pueda; ante un corte, programa el siguiente intento."""
        ahora = time.monotonic()
        if ahora >= self.reintentar_en:
            while (fila := self.cola.siguiente()) is not None:
                ident, datos, imagen, intentos = fila
                try:
                    estado, respuesta = self.cliente.json("POST", "/ingesta/inspecciones/", json.loads(datos))
                except ErrorTransitorio as error:
                    self.cola.reintentar(ident)
                    self.reintentar_en = time.monotonic() + self.espera
                    log.warning(
                        "%s. Reintento en %.0f s; %s pendientes.",
                        error,
                        self.espera,
                        self.cola.tamano(),
                    )
                    self.espera = min(self.ESPERA_MAXIMA, self.espera * 2)
                    break
                except ErrorPermanente as error:
                    gatillo = json.loads(datos)["numero_gatillo"]
                    if error.codigo in CODIGOS_CONFIGURACION:
                        log.error(
                            "Resultado apartado (gatillo %s): %s. Revise el lote en la pantalla de planta "
                            "y ejecute 'python agente.py reencolar --lote CODIGO'.",
                            gatillo,
                            error,
                        )
                    else:
                        log.error("Resultado apartado (gatillo %s): %s", gatillo, error)
                    self.cola.apartar(
                        ident,
                        f"{error} [{error.codigo}]" if error.codigo else str(error),
                    )
                    continue
                if imagen and Path(imagen).exists():
                    try:
                        self.cliente.subir_imagen(respuesta["id"], imagen)
                    except ErrorTransitorio as error:
                        # Sin confirmar: el reenvío lo reconoce el servidor y solo falta la imagen.
                        self.cola.reintentar(ident)
                        self.reintentar_en = time.monotonic() + self.espera
                        log.warning(
                            "Imagen de la inspección %s pendiente: %s. Reintento en %.0f s.",
                            respuesta["id"],
                            error,
                            self.espera,
                        )
                        self.espera = min(self.ESPERA_MAXIMA, self.espera * 2)
                        break
                self.cola.confirmar(ident)
                self.espera = 1.0
                log.info(
                    "Gatillo %s enviado: %s%s",
                    json.loads(datos)["numero_gatillo"],
                    respuesta.get("estado"),
                    " (reenvío reconocido)" if estado == 200 else "",
                )
        if ahora - self.ultimo_latido >= 30:
            self.latido()

    def latido(self) -> None:
        self.ultimo_latido = time.monotonic()
        try:
            self.cliente.json(
                "POST",
                "/ingesta/estado/",
                {
                    "pendientes": self.cola.tamano(),
                    "capacidad": self.cola.capacidad,
                    "version_agente": VERSION,
                },
            )
        except (ErrorTransitorio, ErrorPermanente) as error:
            log.debug("Latido no enviado: %s", error)


# Fuentes de resultados


def imagen_simulada(angulo: float, minimo: float, maximo: float, ancho: int = 400, alto: int = 300) -> bytes:
    """
    PNG del plato visto desde arriba, como la imagen diagnóstica de la cámara: el sector
    de tolerancia en verde y la dirección de salida en naranjo. Se dibuja píxel a píxel
    para no depender de librerías externas.
    """
    cx, cy, r = ancho / 2, alto / 2, alto * 0.42
    rad = math.radians(angulo)
    ux, uy = math.sin(rad), -math.cos(rad)  # 0° arriba y sentido horario, igual que la cámara
    filas = bytearray()
    for y in range(alto):
        filas.append(0)  # cada fila del PNG parte con su tipo de filtro (0 = ninguno)
        for x in range(ancho):
            dx, dy = x - cx, y - cy
            distancia = math.hypot(dx, dy)
            color = (14, 16, 20)
            if distancia <= r and (math.degrees(math.atan2(dx, -dy)) - minimo) % 360 <= maximo - minimo:
                color = (30, 70, 50)
            if abs(distancia - r) <= 1.5:
                color = (90, 96, 108)
            if 0 <= dx * ux + dy * uy <= r and abs(dx * uy - dy * ux) <= 2.5:
                color = (255, 140, 40)
            if math.hypot(dx - r * ux, dy - r * uy) <= 8:
                color = (255, 190, 80)
            filas.extend(color)

    def bloque(tipo: bytes, datos: bytes) -> bytes:
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))

    cabecera = struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0)  # 8 bits por canal, RGB
    return (
        b"\x89PNG\r\n\x1a\n"
        + bloque(b"IHDR", cabecera)
        + bloque(b"IDAT", zlib.compress(bytes(filas), 9))
        + bloque(b"IEND", b"")
    )


def consultar_lote(config: Config, cliente: Cliente) -> dict | None:
    """
    Lote y tolerancia con que trabaja la línea. Con AZA_LOTE fijo se usa ese lote;
    si no, el que el operador dejó en curso en la pantalla de planta. None si no hay.
    """
    ruta = f"/ingesta/lotes/{config.lote}/receta-vigente/" if config.lote else "/ingesta/lote-en-curso/"
    try:
        datos = cliente.json("GET", ruta)[1]
    except ErrorPermanente as error:
        if error.codigo in {"sin_lote_en_curso", "lote_no_registrado"}:
            return None
        raise
    return datos


def simular(
    config: Config,
    cola: Cola,
    despachador: Despachador,
    intervalo: float,
    cantidad: int | None,
) -> None:
    """
    Genera resultados simulados con un subconjunto de los campos del metricas.json real
    y su imagen diagnóstica, que se envía igual que la de la cámara. Sigue al lote en
    curso: si el operador lo cambia, los ángulos pasan a rodear la tolerancia nueva, y
    si no hay ninguno espera, como una línea detenida.
    """
    carpeta_imagenes = Path(tempfile.gettempdir()) / "aza_planta_simulada"
    carpeta_imagenes.mkdir(exist_ok=True)
    vigente = None
    # Último aviso mostrado ("sin_red" o "sin_lote"), para no repetirlo en cada vuelta.
    aviso = None
    gatillo = int(time.time()) % 1_000_000
    desvio = 0.0
    generados = 0
    proximo = time.monotonic()
    while cantidad is None or generados < cantidad:
        if time.monotonic() >= proximo:
            proximo = time.monotonic() + intervalo
            try:
                actual = consultar_lote(config, despachador.cliente)
            except ErrorTransitorio as error:
                if vigente is None:
                    # Sin red y sin un lote conocido no hay tolerancia con qué simular: se espera.
                    if aviso != "sin_red":
                        log.warning("Sin conexión con el servidor (%s). Se reintenta cada %.0f s.", error, intervalo)
                    aviso = "sin_red"
                    despachador.ciclo()
                    time.sleep(0.5)
                    continue
                actual = vigente  # sin red la cámara sigue midiendo con la última tolerancia conocida
            except ErrorPermanente as error:
                sys.exit(f"El servidor rechazó la consulta del lote: {error}")
            if actual is None:
                if aviso != "sin_lote":
                    log.info("No hay un lote en curso: la línea queda detenida hasta que se inicie uno.")
                vigente, aviso = None, "sin_lote"
                despachador.ciclo()
                time.sleep(0.5)
                continue
            if vigente is None or actual["lote"] != vigente["lote"]:
                desvio = 0.0
                log.info(
                    "Simulando sobre el lote %s, receta %s (%.0f° a %.0f°)",
                    actual["lote"],
                    actual["receta"],
                    float(actual.get("limite_min") or 0),
                    float(actual.get("limite_max") or 90),
                )
            vigente, aviso = actual, None
            minimo = float(vigente.get("limite_min") or 0)
            maximo = float(vigente.get("limite_max") or 90)
            centro, semi = (minimo + maximo) / 2, (maximo - minimo) / 2
            desvio = 0.82 * desvio + random.gauss(0, semi * 0.2)  # noqa: S311
            if random.random() < 0.05:  # noqa: S311
                desvio += random.choice([-1, 1]) * semi * random.uniform(0.9, 1.6)  # noqa: S311
            angulo = (centro + desvio + random.gauss(0, semi * 0.12)) % 360.0  # noqa: S311
            confianza = "baja" if random.random() < 0.03 else "alta"  # noqa: S311
            momento = hora_local().replace(microsecond=0)
            gatillo += 1
            datos = {
                "numero_gatillo": gatillo,
                "fecha_hora": momento.isoformat(),
                # Vacío: el servidor lo asocia al lote que estaba en curso a esa hora.
                "codigo_lote": config.lote,
                "angulo_salida": f"{angulo:.2f}",
                "confianza_angulo": confianza,
                "confianza_salida": "alta",
                "total_frames": random.randint(126, 134),  # noqa: S311
                "frame_angulo": random.randint(20, 50),  # noqa: S311
                "operador": config.operador,
                "metricas": {
                    "exit_angle_deg": round(angulo, 2),
                    "angle_confidence": confianza,
                    "scene": "salida_rollo",
                    "simulado": True,
                },
            }
            imagen = carpeta_imagenes / f"Trigger_{gatillo}.png"
            imagen.write_bytes(imagen_simulada(angulo, minimo, maximo))
            if cola.encolar(datos, str(imagen)):
                generados += 1
                log.info("Gatillo %s encolado: %.2f°", gatillo, angulo)
        despachador.ciclo()
        time.sleep(0.5)
    while cola.tamano():
        despachador.ciclo()
        time.sleep(1)


class GatilloIlegible(Exception):
    """El metricas.json existe pero no se puede leer (por ejemplo, a medio escribir)."""


def momento_del_gatillo(fecha: str, hora: str) -> datetime:
    """APP-AZA nombra la carpeta con la hora local del equipo (time.localtime)."""
    return hora_local(datetime.strptime(fecha + hora, "%Y%m%d%H%M%S"))


def sin_valores_invalidos(valor):
    """El JSON de la cámara puede traer NaN o infinito; la API solo acepta JSON estándar."""
    if isinstance(valor, float) and not math.isfinite(valor):
        return None
    if isinstance(valor, dict):
        return {clave: sin_valores_invalidos(v) for clave, v in valor.items()}
    if isinstance(valor, list):
        return [sin_valores_invalidos(v) for v in valor]
    return valor


def leer_gatillo(carpeta: Path, config: Config) -> tuple[dict, str | None] | None:
    """
    Convierte una carpeta Trigger_NNNN_AAAAMMDD_HHMMSS del sistema de captura en un
    resultado. Devuelve None si la ráfaga todavía no termina de analizarse.
    Una ráfaga sin ángulo (la cámara no detectó la salida o el plato) también se
    envía: el servidor la registra como no concluyente y ningún batch desaparece.
    """
    coincidencia = PATRON_GATILLO.match(carpeta.name)
    metricas_ruta = carpeta / "metricas.json"
    if not coincidencia or not metricas_ruta.exists():
        return None
    numero, fecha, hora = coincidencia.groups()
    try:
        metricas = sin_valores_invalidos(json.loads(metricas_ruta.read_text(encoding="utf-8")))
    except (ValueError, OSError) as error:
        raise GatilloIlegible(str(error)) from error
    if not isinstance(metricas, dict):
        raise GatilloIlegible("metricas.json no contiene un objeto")
    # La ruta completa de la imagen en el equipo de planta no sale de la planta.
    if metricas.get("diagnostic_path"):
        metricas["diagnostic_path"] = Path(str(metricas["diagnostic_path"])).name
    angulo = metricas.get("exit_angle_deg")
    datos = {
        "numero_gatillo": int(numero),
        "fecha_hora": momento_del_gatillo(fecha, hora).isoformat(),
        "codigo_lote": config.lote,
        "angulo_salida": None if angulo is None else f"{float(angulo):.2f}",
        "confianza_angulo": str(metricas.get("angle_confidence", "")).lower(),
        "confianza_salida": str(metricas.get("exit_confidence", "")).lower(),
        "total_frames": metricas.get("total_frames"),
        "frame_angulo": metricas.get("angle_frame"),
        "operador": config.operador,
        "metricas": metricas,
    }
    imagen = carpeta / "resultado_analisis.png"
    return datos, (str(imagen) if imagen.exists() else None)


PASADAS_ANTES_DE_DESCARTAR = 30  # una pasada cada 2 s: un minuto sin poder leer el archivo


def vigilar(
    config: Config,
    cola: Cola,
    despachador: Despachador,
    raiz: Path,
    desde: datetime | None,
) -> None:
    if not raiz.is_dir():
        sys.exit(f"No existe la carpeta de resultados {raiz}.")
    # La primera vez solo se toma lo que se capture desde ese momento: las ráfagas
    # antiguas quedarían asociadas al lote de hoy. Para cargarlas, se usa --desde.
    if desde is None:
        guardado = cola.ajuste("vigilar_desde") or cola.fijar_ajuste("vigilar_desde", hora_local().isoformat())
        desde = datetime.fromisoformat(guardado)
    procesados = cola.procesados()
    ilegibles: dict[str, int] = {}
    log.info("Vigilando %s (ráfagas desde %s)", raiz, f"{desde:%d-%m-%Y %H:%M}")
    while True:
        for carpeta in sorted(raiz.glob("*/Trigger_*")):
            nombre = carpeta.name
            coincidencia = PATRON_GATILLO.match(nombre)
            if nombre in procesados or coincidencia is None or not carpeta.is_dir():
                continue
            if momento_del_gatillo(*coincidencia.groups()[1:]) < desde:
                procesados.add(nombre)  # anterior al inicio: no se envía
                continue
            try:
                resultado = leer_gatillo(carpeta, config)
            except GatilloIlegible as error:
                ilegibles[nombre] = ilegibles.get(nombre, 0) + 1
                if ilegibles[nombre] >= PASADAS_ANTES_DE_DESCARTAR:
                    log.error(
                        "No se pudo leer %s/metricas.json: %s. Queda registrado como ilegible.",
                        nombre,
                        error,
                    )
                    cola.registrar_ilegible(nombre, f"metricas.json ilegible: {error}")
                    cola.marcar_procesado(nombre)
                    procesados.add(nombre)
                continue
            if resultado is not None and cola.encolar(*resultado):
                cola.marcar_procesado(nombre)
                procesados.add(nombre)
        despachador.ciclo()
        time.sleep(2)


def main() -> None:
    parser = argparse.ArgumentParser(description="Agente de planta AZA: cola local y envío confiable.")
    sub = parser.add_subparsers(dest="modo", required=True)
    p_sim = sub.add_parser("simular", help="Genera resultados simulados")
    p_sim.add_argument("--intervalo", type=float, default=8.0, help="Segundos entre batches simulados")
    p_sim.add_argument(
        "--cantidad",
        type=int,
        default=None,
        help="Cantidad de resultados; sin valor, indefinido",
    )
    p_vig = sub.add_parser("vigilar", help="Lee la carpeta de resultados del sistema de captura")
    p_vig.add_argument("--carpeta", type=Path, required=True)
    p_vig.add_argument(
        "--desde",
        type=lambda texto: hora_local(datetime.fromisoformat(texto)),
        default=None,
        help="Carga también las ráfagas desde esta fecha (AAAA-MM-DD). Sin valor, solo las nuevas.",
    )
    sub.add_parser("estado", help="Muestra la cola local")
    p_re = sub.add_parser("reencolar", help="Devuelve a la cola los resultados apartados")
    p_re.add_argument("--lote", default=None, help="Código de lote que reemplaza al que traían")
    argumentos = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )
    config = Config()
    cola = Cola(config.cola, config.capacidad)
    if argumentos.modo == "estado":
        print(f"Pendientes: {cola.tamano()} de {cola.capacidad}. Apartados: {cola.apartados()}.")
        return
    if argumentos.modo == "reencolar":
        devueltos = cola.reencolar(argumentos.lote)
        print(f"{devueltos} resultados devueltos a la cola. Se envían la próxima vez que corra el agente.")
        return
    despachador = Despachador(cola, Cliente(config))
    try:
        if argumentos.modo == "simular":
            simular(config, cola, despachador, argumentos.intervalo, argumentos.cantidad)
        else:
            vigilar(config, cola, despachador, argumentos.carpeta, argumentos.desde)
    except KeyboardInterrupt:
        log.info("Agente detenido. Quedan %s resultados en la cola local.", cola.tamano())


if __name__ == "__main__":
    main()
