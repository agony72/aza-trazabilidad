"""Reglas de alarma que configura el administrador y los eventos que generan."""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.inspecciones.models import Inspeccion


class TipoRegla(models.TextChoices):
    RECHAZOS_CONSECUTIVOS = "RECHAZOS_CONSECUTIVOS", "Rechazos consecutivos"
    DERIVA_SOSTENIDA = "DERIVA_SOSTENIDA", "Deriva sostenida del ángulo"
    NO_CONCLUYENTES_CONSECUTIVOS = "NO_CONCLUYENTES_CONSECUTIVOS", "No concluyentes consecutivos"


class Severidad(models.TextChoices):
    BAJA = "BAJA", "Baja"
    MEDIA = "MEDIA", "Media"
    ALTA = "ALTA", "Alta"
    CRITICA = "CRITICA", "Crítica"


class ReglaAlarma(models.Model):
    """
    Condición sobre los resultados almacenados que genera un evento (REGLA_ALARMA).

    `parametro` es la cantidad de inspecciones consecutivas que dispara la
    regla. Es numérico porque todas las reglas son conteos, y así se valida
    también en la base de datos.
    """

    nombre = models.CharField(max_length=60, unique=True)
    tipo = models.CharField(max_length=30, choices=TipoRegla.choices)
    parametro = models.PositiveSmallIntegerField(validators=[MinValueValidator(2), MaxValueValidator(50)])
    severidad = models.CharField(max_length=15, choices=Severidad.choices, default=Severidad.MEDIA)
    activa = models.BooleanField(default=True)

    class Meta:
        db_table = "regla_alarma"
        verbose_name = "regla de alarma"
        verbose_name_plural = "reglas de alarma"
        ordering = ["nombre"]
        indexes = [models.Index(fields=["activa"], name="regla_alarma_activa_idx")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(parametro__gte=2, parametro__lte=50), name="regla_alarma_parametro_ck"
            )
        ]

    def __str__(self):
        return self.nombre


class Evento(models.Model):
    """
    Ocurrencia de una regla de alarma (entidad EVENTO).

    El contenido no se edita; solo se registra una vez que fue atendido, por
    quién y cuándo.
    """

    inspeccion = models.ForeignKey(Inspeccion, on_delete=models.PROTECT, null=True, blank=True, related_name="eventos")
    regla = models.ForeignKey(ReglaAlarma, on_delete=models.PROTECT, related_name="eventos")
    # Momento de la inspección que disparó la regla: así el evento se ordena junto a su causa.
    fecha_hora = models.DateTimeField(default=timezone.now)
    severidad = models.CharField(max_length=15, choices=Severidad.choices)
    mensaje = models.CharField(max_length=200)
    atendido = models.BooleanField(default=False)
    atendido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    atendido_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "evento"
        verbose_name = "evento"
        verbose_name_plural = "eventos"
        ordering = ["-fecha_hora", "-id"]
        indexes = [
            models.Index(fields=["fecha_hora"], name="evento_fecha_idx"),
            models.Index(fields=["atendido"], name="evento_atendido_idx"),
        ]

    def __str__(self):
        return self.mensaje
