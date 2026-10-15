"""
Regla del veredicto.

Función pura, sin base de datos: se prueba de forma aislada y es la misma
que usan la ingesta, el simulador y cualquier recálculo de auditoría.
"""

from decimal import Decimal

from django.db import models


class Estado(models.TextChoices):
    APROBADO = "APROBADO", "Aprobado"
    RECHAZADO = "RECHAZADO", "Rechazado"
    SIN_RECETA = "SIN_RECETA", "Sin receta"
    NO_CONCLUYENTE = "NO_CONCLUYENTE", "No concluyente"


class Confianza(models.TextChoices):
    ALTA = "alta", "Alta"
    MEDIA = "media", "Media"
    BAJA = "baja", "Baja"


# Estados que entran al cálculo de la tasa de aprobación.
ESTADOS_COMPUTABLES = (Estado.APROBADO, Estado.RECHAZADO)


def determinar_estado(
    angulo: Decimal | None,
    limite_min: Decimal | None,
    limite_max: Decimal | None,
    confianza_angulo: str | None = None,
    confianza_salida: str | None = None,
) -> Estado:
    """
    - Sin ángulo (la cámara no detectó la salida o el plato) -> No concluyente.
    - Confianza baja en la medición o en la detección de salida -> No concluyente,
      con independencia del ángulo.
    - Sin versión de receta vigente -> Sin receta.
    - Ángulo dentro de [mínimo, máximo], ambos inclusive -> Aprobado.
    - Fuera del intervalo -> Rechazado.
    """
    if angulo is None or Confianza.BAJA in (confianza_angulo, confianza_salida):
        return Estado.NO_CONCLUYENTE
    if limite_min is None or limite_max is None:
        return Estado.SIN_RECETA
    if limite_min <= angulo <= limite_max:
        return Estado.APROBADO
    return Estado.RECHAZADO


def distancia_angular(a: Decimal, b: Decimal) -> Decimal:
    """Distancia más corta entre dos ángulos sobre el plato circular (0 a 180°)."""
    diferencia = abs(a - b) % 360
    return min(diferencia, 360 - diferencia)


def desviacion_del_centro(angulo: Decimal, limite_min: Decimal, limite_max: Decimal) -> Decimal:
    """Distancia angular entre el ángulo y el centro del intervalo de tolerancia."""
    return distancia_angular(angulo, (limite_min + limite_max) / 2)
