"""Cada inspección nueva se evalúa contra las reglas de alarma activas."""

from django.dispatch import receiver

from apps.alarmas import motor
from apps.inspecciones.senales import inspeccion_registrada


@receiver(inspeccion_registrada, dispatch_uid="alarmas_evaluar_inspeccion")
def evaluar_inspeccion(sender, inspeccion, **kwargs):
    motor.evaluar(inspeccion)
