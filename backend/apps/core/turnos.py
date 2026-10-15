"""Derivación del turno de producción a partir de la hora local de Chile continental."""

from datetime import datetime, time

from django.conf import settings
from django.utils import timezone


def _inicios() -> list[tuple[str, time]]:
    turnos = [(codigo, time.fromisoformat(hora)) for codigo, hora in settings.AZA["TURNOS"]]
    return sorted(turnos, key=lambda turno: turno[1])


def turno_de(momento: datetime) -> str:
    """Código del turno vigente en `momento`."""
    hora_local = timezone.localtime(momento).time()
    inicios = _inicios()
    # Antes del primer inicio del día rige el último turno del día anterior.
    vigente = inicios[-1][0]
    for codigo, inicio in inicios:
        if hora_local >= inicio:
            vigente = codigo
    return vigente


def codigos_turno() -> list[str]:
    return [codigo for codigo, _ in _inicios()]
