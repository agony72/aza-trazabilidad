"""Modelo de inspección: el resultado de cada batch, que no se edita ni se borra."""

from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from apps.captura.models import EquipoCaptura
from apps.core.inmutable import RegistroInmutableError
from apps.inspecciones.dominio import Confianza, Estado
from apps.produccion.models import Batch
from apps.recetas.models import VersionReceta


class InspeccionQuerySet(models.QuerySet):
    """
    Una inspección no se edita ni se borra. La única excepción son
    las tres columnas de retención, que solo pueden avanzar en un sentido:
    registrar la evidencia una vez, marcarla como eliminada y desvincular al
    operador cuando vence su plazo (Ley N.º 21.719).
    """

    def update(self, **kwargs):
        raise RegistroInmutableError("Las inspecciones no se modifican.")

    def delete(self):
        raise RegistroInmutableError("Las inspecciones no se eliminan.")

    def actualizar_columnas_permitidas(self, **kwargs):
        """
        Única forma de cambiar una inspección ya guardada, y solo en tres columnas: la ruta de
        su imagen (una vez), la fecha en que la retención borró esa imagen y el operador, que la
        retención desvincula al año. La medición y el veredicto no se tocan nunca.
        """
        permitidos = {"uri_evidencia", "evidencia_eliminada_en", "operador"}
        if not set(kwargs) <= permitidos:
            raise RegistroInmutableError("Solo pueden cambiar la imagen, su fecha de borrado y el operador.")
        return super().update(**kwargs)

    def computables(self):
        from apps.inspecciones.dominio import ESTADOS_COMPUTABLES

        return self.filter(estado__in=ESTADOS_COMPUTABLES)


class Inspeccion(models.Model):
    """Resultado de una inspección de salida del alambrón (entidad INSPECCION)."""

    batch = models.OneToOneField(Batch, on_delete=models.PROTECT, related_name="inspeccion")
    # Ya está indexada por inspeccion_version_idx (en Meta), por eso no se pide el índice automático.
    version_receta = models.ForeignKey(
        VersionReceta, on_delete=models.PROTECT, null=True, blank=True, related_name="inspecciones", db_index=False
    )
    operador = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    equipo = models.ForeignKey(
        EquipoCaptura, on_delete=models.PROTECT, null=True, blank=True, related_name="inspecciones"
    )
    fecha_hora = models.DateTimeField()
    # Nulo cuando la cámara no logró medir: el batch queda registrado como no concluyente.
    angulo_salida = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("360"))],
    )
    confianza_angulo = models.CharField(max_length=10, choices=Confianza.choices, blank=True)
    confianza_salida = models.CharField(max_length=10, choices=Confianza.choices, blank=True)
    # Copia de los límites vigentes al registrar (redundancia deliberada).
    limite_min_aplicado = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    limite_max_aplicado = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    estado = models.CharField(max_length=15, choices=Estado.choices)
    total_frames = models.PositiveSmallIntegerField(null=True, blank=True)
    frame_angulo = models.PositiveSmallIntegerField(null=True, blank=True)
    # Dato semiestructurado: el metricas.json completo tal como lo produjo la cámara.
    metricas = models.JSONField(default=dict, blank=True)
    uri_evidencia = models.CharField(max_length=255, blank=True, null=True)
    evidencia_eliminada_en = models.DateTimeField(null=True, blank=True)
    recibida_en = models.DateTimeField(auto_now_add=True)

    objects = InspeccionQuerySet.as_manager()

    class Meta:
        db_table = "inspeccion"
        verbose_name = "inspección"
        verbose_name_plural = "inspecciones"
        ordering = ["-fecha_hora", "-id"]
        indexes = [
            models.Index(fields=["fecha_hora"], name="inspeccion_fecha_idx"),
            models.Index(fields=["estado", "fecha_hora"], name="inspeccion_estado_fecha_idx"),
            models.Index(fields=["version_receta"], name="inspeccion_version_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(angulo_salida__gte=0, angulo_salida__lte=360),
                name="inspeccion_angulo_rango_ck",
            ),
            models.CheckConstraint(
                condition=Q(angulo_salida__isnull=False) | Q(estado=Estado.NO_CONCLUYENTE),
                name="inspeccion_sin_angulo_no_concluyente_ck",
            ),
            models.CheckConstraint(
                condition=Q(estado__in=[e.value for e in Estado]),
                name="inspeccion_estado_ck",
            ),
            models.CheckConstraint(
                condition=Q(confianza_angulo__in=["", *Confianza.values], confianza_salida__in=["", *Confianza.values]),
                name="inspeccion_confianza_ck",
            ),
            # Si hubo versión de receta, los límites aplicados quedaron copiados.
            models.CheckConstraint(
                condition=Q(version_receta__isnull=True)
                | Q(limite_min_aplicado__isnull=False, limite_max_aplicado__isnull=False),
                name="inspeccion_limites_copiados_ck",
            ),
        ]

    def __str__(self):
        return f"Inspección {self.pk} · {self.get_estado_display()}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RegistroInmutableError("La inspección ya fue registrada: no se modifica.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RegistroInmutableError("Las inspecciones no se eliminan.")

    @property
    def evidencia_disponible(self) -> bool:
        return bool(self.uri_evidencia) and self.evidencia_eliminada_en is None
