"""Tareas que corren una vez al día a una hora fija (respaldo y retención en el servidor)."""

import logging
import time as reloj
from datetime import UTC, datetime, time, timedelta

from django.utils import timezone

log = logging.getLogger("aza.tareas")


def leer_hora(texto: str) -> time:
    """Convierte "03:00" en una hora; avisa con un mensaje claro si el formato no sirve."""
    try:
        return datetime.strptime(texto, "%H:%M").time()
    except ValueError as error:
        raise ValueError(f"La hora debe tener el formato HH:MM, por ejemplo 03:00 (llegó {texto!r}).") from error


def segundos_hasta(hora: time, ahora: datetime) -> float:
    """Segundos que faltan para la próxima vez que el reloj marque esa hora."""
    proxima = ahora.replace(hour=hora.hour, minute=hora.minute, second=0, microsecond=0)
    if proxima <= ahora:
        proxima += timedelta(days=1)
    # La resta se hace en UTC para que el día del cambio de horario no corra la espera una hora.
    return (proxima.astimezone(UTC) - ahora.astimezone(UTC)).total_seconds()


def repetir_cada_dia(hora: time, tarea, dormir=reloj.sleep, ahora=timezone.localtime) -> None:
    """Espera hasta la hora indicada, ejecuta la tarea y vuelve a esperar al día siguiente.

    Si la tarea falla una noche, el error queda en el registro y se intenta de nuevo al día
    siguiente: una falla aislada no detiene los respaldos de los días que vienen.
    """
    while True:
        dormir(segundos_hasta(hora, ahora()))
        try:
            tarea()
        except Exception:
            log.exception("tarea_diaria_fallida", extra={"hora": hora.strftime("%H:%M")})
