"""Recetas y sus versiones de tolerancia."""

from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

ANGULO_MIN = Decimal("0")
ANGULO_MAX = Decimal("360")


class Receta(models.Model):
    """Producto a laminar: espesor y materialidad del alambrón (entidad RECETA)."""

    nombre = models.CharField(max_length=60, unique=True)
    descripcion = models.CharField(max_length=200, blank=True)
    activa = models.BooleanField(default=True)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "receta"
        verbose_name = "receta"
        verbose_name_plural = "recetas"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class VersionRecetaQuerySet(models.QuerySet):
    def vigentes_en(self, momento):
        """Versiones que regían en `momento` (vigente_desde <= momento < vigente_hasta)."""
        return self.filter(vigente_desde__lte=momento).filter(
            Q(vigente_hasta__isnull=True) | Q(vigente_hasta__gt=momento)
        )


class VersionReceta(models.Model):
    """
    Juego de tolerancias de una receta con su período de vigencia (VERSION_RECETA).

    Una versión no se edita: modificar los límites cierra la versión vigente y
    crea una nueva. Lo único que cambia una vez es `vigente_hasta`.
    """

    # receta_id va primero en version_receta_numero_uq y en version_receta_vigencia_idx, que ya sirven
    # para buscar por receta; un índice solo de receta_id sería redundante.
    receta = models.ForeignKey(Receta, on_delete=models.PROTECT, related_name="versiones", db_index=False)
    numero_version = models.PositiveSmallIntegerField()
    limite_min = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[MinValueValidator(ANGULO_MIN), MaxValueValidator(ANGULO_MAX)],
    )
    limite_max = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[MinValueValidator(ANGULO_MIN), MaxValueValidator(ANGULO_MAX)],
    )
    vigente_desde = models.DateTimeField()
    vigente_hasta = models.DateTimeField(null=True, blank=True)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")

    objects = VersionRecetaQuerySet.as_manager()

    class Meta:
        db_table = "version_receta"
        verbose_name = "versión de receta"
        verbose_name_plural = "versiones de receta"
        ordering = ["receta", "-numero_version"]
        constraints = [
            models.UniqueConstraint(fields=["receta", "numero_version"], name="version_receta_numero_uq"),
            # Una sola versión abierta por receta.
            models.UniqueConstraint(
                fields=["receta"],
                condition=Q(vigente_hasta__isnull=True),
                name="version_receta_una_vigente_uq",
            ),
            models.CheckConstraint(
                condition=Q(limite_min__lt=models.F("limite_max")),
                name="version_receta_min_menor_max_ck",
            ),
            models.CheckConstraint(
                condition=Q(limite_min__gte=0, limite_max__lte=360),
                name="version_receta_rango_ck",
            ),
            models.CheckConstraint(
                condition=Q(vigente_hasta__isnull=True) | Q(vigente_hasta__gt=models.F("vigente_desde")),
                name="version_receta_vigencia_ck",
            ),
        ]
        indexes = [
            models.Index(fields=["receta", "vigente_hasta"], name="version_receta_vigencia_idx"),
        ]

    def __str__(self):
        return f"{self.receta.nombre} v{self.numero_version}"

    @property
    def centro(self) -> Decimal:
        return (self.limite_min + self.limite_max) / 2
