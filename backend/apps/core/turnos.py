"""Derivación del turno de producción a partir de la hora local de Chile continental."""

from datetime import datetime, time, timedelta

from django.conf import settings
from django.utils import timezone


def inicios_de_turno() -> list[tuple[str, time]]:
    turnos = [(codigo, time.fromisoformat(hora)) for codigo, hora in settings.AZA["TURNOS"]]
    return sorted(turnos, key=lambda turno: turno[1])


def turno_de(momento: datetime) -> str:
    """Código del turno vigente en `momento`."""
    hora_local = timezone.localtime(momento).time()
    inicios = inicios_de_turno()
    # Antes del primer inicio del día rige el último turno del día anterior.
    vigente = inicios[-1][0]
    for codigo, inicio in inicios:
        if hora_local >= inicio:
            vigente = codigo
    return vigente


def inicio_del_turno(momento: datetime) -> datetime:
    """Momento en que empezó el turno vigente en `momento` (puede ser el día anterior)."""
    local = timezone.localtime(momento)
    candidatos = []
    for dias_atras in (0, 1):
        dia = (local - timedelta(days=dias_atras)).date()
        for codigo, hora in inicios_de_turno():
            inicio = timezone.make_aware(datetime.combine(dia, hora))
            if inicio <= local:
                candidatos.append(inicio)
    return max(candidatos)


def codigos_turno() -> list[str]:
    return [codigo for codigo, hora in inicios_de_turno()]
