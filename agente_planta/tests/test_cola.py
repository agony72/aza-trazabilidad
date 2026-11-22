"""
Pruebas de la cola local del agente: que ningún resultado se pierda si se corta la red
y que reenviar nunca duplique. No necesitan servidor: el cliente HTTP se reemplaza por
uno falso que simula los cortes.
"""

import json

import pytest

import agente


def resultado(gatillo: int, minuto: int) -> dict:
    return {
        "numero_gatillo": gatillo,
        "fecha_hora": f"2026-11-18T10:{minuto:02d}:00-03:00",
        "angulo_salida": "175.00",
    }


class ClienteFalso:
    """Responde como la API de ingesta. Con `sin_red` lanza el mismo error que un corte real."""

    def __init__(self):
        self.sin_red = False
        self.rechazar_con = None
        self.recibidos = []

    def json(self, metodo, ruta, datos=None):
        if ruta == "/ingesta/estado/":
            return 200, {}
        if self.sin_red:
            raise agente.ErrorTransitorio("Sin conexión con el servidor")
        if self.rechazar_con:
            raise agente.ErrorPermanente("El lote indicado no está registrado", self.rechazar_con)
        self.recibidos.append(datos)
        return 201, {"id": len(self.recibidos), "estado": "APROBADO"}


@pytest.fixture
def cola(tmp_path):
    cola = agente.Cola(tmp_path / "cola.sqlite3", capacidad=10)
    yield cola
    cola.db.close()


@pytest.fixture
def cliente():
    return ClienteFalso()


def despachador(cola, cliente):
    envio = agente.Despachador(cola, cliente)
    # Se adelanta el latido para que las pruebas solo vean los envíos de resultados.
    envio.ultimo_latido = float("inf")
    return envio


def test_con_la_red_caida_el_resultado_queda_en_la_cola(cola, cliente):
    cliente.sin_red = True
    cola.encolar(resultado(1, 0))
    despachador(cola, cliente).ciclo()
    assert cola.tamano() == 1
    assert cola.siguiente()[3] == 1  # un intento registrado


def test_cada_corte_seguido_duplica_la_espera_hasta_un_maximo(cola, cliente):
    cliente.sin_red = True
    cola.encolar(resultado(1, 0))
    envio = despachador(cola, cliente)
    esperas = []
    for vuelta in range(8):
        envio.reintentar_en = 0
        envio.ciclo()
        esperas.append(envio.espera)
    assert esperas[:4] == [2, 4, 8, 16]
    assert max(esperas) == agente.Despachador.ESPERA_MAXIMA


def test_al_volver_la_red_se_envia_todo_en_orden_cronologico(cola, cliente):
    cliente.sin_red = True
    for gatillo, minuto in [(3, 2), (1, 0), (2, 1)]:
        cola.encolar(resultado(gatillo, minuto))
    envio = despachador(cola, cliente)
    envio.ciclo()
    cliente.sin_red = False
    envio.reintentar_en = 0
    envio.ciclo()
    assert [r["numero_gatillo"] for r in cliente.recibidos] == [1, 2, 3]
    assert cola.tamano() == 0
    assert envio.espera == 1.0


def test_el_orden_respeta_el_cambio_de_horario(cola, cliente):
    # 23:45 en horario de verano (-03:00) ocurre antes que 23:30 ya en horario de invierno (-04:00).
    cola.encolar({"numero_gatillo": 2, "fecha_hora": "2026-04-04T23:30:00-04:00", "angulo_salida": "175.00"})
    cola.encolar({"numero_gatillo": 1, "fecha_hora": "2026-04-04T23:45:00-03:00", "angulo_salida": "175.00"})
    despachador(cola, cliente).ciclo()
    assert [r["numero_gatillo"] for r in cliente.recibidos] == [1, 2]


def test_el_archivo_env_acepta_valores_entre_comillas(tmp_path, monkeypatch):
    for clave in ("AZA_PRUEBA_UNO", "AZA_PRUEBA_DOS", "AZA_PRUEBA_TRES"):
        monkeypatch.delenv(clave, raising=False)
    archivo = tmp_path / ".env"
    lineas = [
        "# comentario",
        'AZA_PRUEBA_UNO="aza_abc_def"',
        "AZA_PRUEBA_DOS='L-2026-001'",
        "AZA_PRUEBA_TRES=sin=comillas",
    ]
    archivo.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    agente.cargar_env(archivo)
    assert agente.os.environ["AZA_PRUEBA_UNO"] == "aza_abc_def"
    assert agente.os.environ["AZA_PRUEBA_DOS"] == "L-2026-001"
    assert agente.os.environ["AZA_PRUEBA_TRES"] == "sin=comillas"


def test_el_mismo_gatillo_no_se_encola_dos_veces(cola):
    cola.encolar(resultado(7, 5))
    cola.encolar(resultado(7, 5))
    assert cola.tamano() == 1


def test_los_pendientes_sobreviven_a_un_reinicio_del_equipo(tmp_path):
    ruta = tmp_path / "cola.sqlite3"
    antes = agente.Cola(ruta, capacidad=10)
    antes.encolar(resultado(1, 0))
    antes.encolar(resultado(2, 1))
    antes.db.close()

    despues = agente.Cola(ruta, capacidad=10)
    assert despues.tamano() == 2
    despues.db.close()


def test_con_la_cola_llena_no_se_acepta_mas_y_no_se_pierde_lo_guardado(tmp_path):
    cola = agente.Cola(tmp_path / "cola.sqlite3", capacidad=3)
    aceptados = [cola.encolar(resultado(gatillo, gatillo)) for gatillo in range(1, 5)]
    assert aceptados == [True, True, True, False]
    assert cola.tamano() == 3
    cola.db.close()


def test_un_rechazo_por_lote_se_aparta_y_se_recupera_al_corregirlo(cola, cliente):
    cliente.rechazar_con = "lote_no_registrado"
    cola.encolar({**resultado(1, 0), "codigo_lote": "L-ERRADO"})
    envio = despachador(cola, cliente)
    envio.ciclo()
    assert cola.tamano() == 0
    assert cola.apartados() == 1

    assert cola.reencolar(lote="L-2026-11-001") == 1
    cliente.rechazar_con = None
    envio.ciclo()
    assert cliente.recibidos[0]["codigo_lote"] == "L-2026-11-001"
    assert cola.apartados() == 0


def test_lo_apartado_conserva_el_dato_original(cola, cliente):
    cliente.rechazar_con = "lote_cerrado"
    original = resultado(9, 30)
    cola.encolar(original)
    despachador(cola, cliente).ciclo()
    datos, motivo = cola.db.execute("SELECT datos, motivo FROM rechazados").fetchone()
    assert json.loads(datos) == original
    assert "lote_cerrado" in motivo


class FinDeLaPrueba(Exception):
    """Corta el ciclo de simulación, que en la planta no termina nunca."""


def simular_unas_vueltas(cola, cliente, monkeypatch, vueltas=4):
    config = object.__new__(agente.Config)
    config.lote, config.operador = "", ""
    contador = {"vueltas": 0}

    def dormir(segundos):
        contador["vueltas"] += 1
        if contador["vueltas"] >= vueltas:
            raise FinDeLaPrueba

    monkeypatch.setattr(agente.time, "sleep", dormir)
    with pytest.raises(FinDeLaPrueba):
        agente.simular(config, cola, despachador(cola, cliente), intervalo=0, cantidad=None)


def test_sin_conexion_al_partir_no_dice_que_falta_el_lote(cola, cliente, monkeypatch, caplog):
    cliente.sin_red = True
    with caplog.at_level("INFO", logger="agente"):
        simular_unas_vueltas(cola, cliente, monkeypatch)
    mensajes = [r.getMessage() for r in caplog.records]
    assert sum("Sin conexión con el servidor" in m for m in mensajes) == 1
    assert not any("No hay un lote en curso" in m for m in mensajes)
    assert cola.tamano() == 0


def test_sin_lote_en_curso_lo_avisa_una_sola_vez(cola, cliente, monkeypatch, caplog):
    cliente.rechazar_con = "sin_lote_en_curso"
    with caplog.at_level("INFO", logger="agente"):
        simular_unas_vueltas(cola, cliente, monkeypatch)
    mensajes = [r.getMessage() for r in caplog.records]
    assert sum("No hay un lote en curso" in m for m in mensajes) == 1
