"""Lotes de producción y batches."""

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q

from apps.recetas.models import Receta


class Lote(models.Model):
    """Agrupación de producción usada para trazabilidad y reclamos (entidad LOTE)."""

    codigo = models.CharField(
        max_length=40,
        unique=True,
        validators=[
            RegexValidator(
                r"^[A-Za-z0-9][A-Za-z0-9._-]{1,39}$",
                "El código de lote solo admite letras, números, punto, guion y guion bajo.",
            )
        ],
    )
    receta = models.ForeignKey(Receta, on_delete=models.PROTECT, related_name="lotes")
    fecha_inicio = models.DateTimeField()
    fecha_termino = models.DateTimeField(null=True, blank=True)
    observacion = models.CharField(max_length=200, blank=True)
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = "lote"
        verbose_name = "lote"
        verbose_name_plural = "lotes"
        ordering = ["-fecha_inicio"]
        indexes = [models.Index(fields=["fecha_inicio"], name="lote_fecha_inicio_idx")]
        constraints = [
            models.CheckConstraint(
                condition=Q(fecha_termino__isnull=True) | Q(fecha_termino__gte=models.F("fecha_inicio")),
                name="lote_fechas_ck",
            )
        ]

    def __str__(self):
        return self.codigo

    @property
    def en_curso(self) -> bool:
        return self.fecha_termino is None


class Batch(models.Model):
    """
    Evento de producción disparado por un gatillo de cámara (entidad BATCH).

    La combinación número de gatillo + marca temporal identifica la ráfaga de
    forma única: es lo que hace idempotente el reenvío.
    El turno se congela al registrar (redundancia deliberada).
    """

    lote = models.ForeignKey(Lote, on_delete=models.PROTECT, related_name="batches")
    numero_gatillo = models.PositiveIntegerField()
    fecha_hora_gatillo = models.DateTimeField()
    turno = models.CharField(max_length=10, blank=True)

    class Meta:
        db_table = "batch"
        verbose_name = "batch"
        verbose_name_plural = "batches"
        ordering = ["-fecha_hora_gatillo"]
        constraints = [
            models.UniqueConstraint(fields=["numero_gatillo", "fecha_hora_gatillo"], name="batch_gatillo_fecha_uq")
        ]
        indexes = [models.Index(fields=["lote"], name="batch_lote_idx")]

    def __str__(self):
        return f"Gatillo {self.numero_gatillo} ({self.fecha_hora_gatillo:%Y-%m-%d %H:%M:%S})"
