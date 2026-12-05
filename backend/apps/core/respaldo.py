"""Respaldo de la base con pg_dump y rotación de copias.

Se guardan las 7 copias diarias más recientes, la última de cada una de las 4 semanas
más recientes y la última de cada uno de los 12 meses más recientes. Una misma copia
puede contar para más de un grupo.
"""

import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from django.conf import settings

PATRON = re.compile(r"^aza_(\d{4}-\d{2}-\d{2}_\d{4})\.dump$")
FORMATO_FECHA = "%Y-%m-%d_%H%M"

DIARIAS = 7
SEMANALES = 4
MENSUALES = 12


def configuracion_base():
    return settings.DATABASES["default"]


def nombre_respaldo(momento):
    return f"aza_{momento.strftime(FORMATO_FECHA)}.dump"


def fecha_de(nombre):
    coincidencia = PATRON.match(nombre)
    if not coincidencia:
        return None
    return datetime.strptime(coincidencia.group(1), FORMATO_FECHA)


def copias_a_conservar(nombres, diarias=DIARIAS, semanales=SEMANALES, mensuales=MENSUALES):
    """Devuelve el conjunto de nombres que se conservan. Los que no siguen el patrón no se tocan."""
    fechados = sorted(((fecha_de(n), n) for n in nombres if fecha_de(n)), reverse=True)
    conservar = set()

    dias_vistos = []
    semanas_vistas = []
    meses_vistos = []
    for fecha, nombre in fechados:
        dia = fecha.date()
        semana = fecha.isocalendar()[:2]
        mes = (fecha.year, fecha.month)
        # Por cada día, semana o mes se queda la copia más reciente (la lista va de nueva a vieja).
        if dia not in dias_vistos and len(dias_vistos) < diarias:
            dias_vistos.append(dia)
            conservar.add(nombre)
        if semana not in semanas_vistas and len(semanas_vistas) < semanales:
            semanas_vistas.append(semana)
            conservar.add(nombre)
        if mes not in meses_vistos and len(meses_vistos) < mensuales:
            meses_vistos.append(mes)
            conservar.add(nombre)

    conservar.update(n for n in nombres if not fecha_de(n))
    return conservar


def buscar_pg_dump():
    """pg_dump desde el PATH; en Windows también se busca en la instalación de PostgreSQL."""
    ruta = shutil.which("pg_dump")
    if ruta:
        return ruta
    instaladas = sorted(Path("C:/Program Files/PostgreSQL").glob("*/bin/pg_dump.exe"))
    if instaladas:
        return str(instaladas[-1])
    raise FileNotFoundError("No se encontró pg_dump. Instale el cliente de PostgreSQL o agréguelo al PATH.")


def respaldar(base, carpeta, momento):
    """Crea la copia con pg_dump en formato comprimido y devuelve su ruta."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / nombre_respaldo(momento)
    temporal = destino.with_suffix(".parcial")
    entorno = os.environ.copy()
    if base.get("PASSWORD"):
        entorno["PGPASSWORD"] = base["PASSWORD"]
    comando = [
        buscar_pg_dump(),
        "--format=custom",
        "--host",
        str(base.get("HOST") or "localhost"),
        "--port",
        str(base.get("PORT") or "5432"),
        "--username",
        base["USER"],
        "--file",
        str(temporal),
        base["NAME"],
    ]
    # La lista de argumentos sale de la configuración del servidor, no de lo que escribe un usuario.
    subprocess.run(comando, env=entorno, check=True, capture_output=True, text=True)  # noqa: S603
    # Se escribe con otro nombre y se renombra al final: una copia a medias nunca queda con nombre de copia buena.
    temporal.replace(destino)
    return destino


def rotar(carpeta):
    """Borra las copias que ya no corresponde guardar y devuelve sus nombres."""
    carpeta = Path(carpeta)
    nombres = [archivo.name for archivo in carpeta.iterdir() if archivo.is_file()]
    conservar = copias_a_conservar(nombres)
    borradas = []
    for nombre in sorted(nombres):
        if nombre not in conservar:
            (carpeta / nombre).unlink()
            borradas.append(nombre)
    return borradas
