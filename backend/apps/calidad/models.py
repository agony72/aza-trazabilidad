"""Observaciones que se agregan a una inspección sin modificarla."""

from django.conf import settings
from django.db import models

from apps.core.inmutable import ModeloSoloAnexado
from apps.inspecciones.models import Inspeccion


class Observacion(ModeloSoloAnexado):
    """
    Comentario anexo a una inspección (entidad OBSERVACION).

    Es la vía para corregir o contextualizar un registro sin alterarlo:
    se anexa y no se edita ni se borra.
    """

    # Indexada por observacion_inspeccion_idx (en Meta).
    inspeccion = models.ForeignKey(Inspeccion, on_delete=models.PROTECT, related_name="observaciones", db_index=False)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    fecha_hora = models.DateTimeField(auto_now_add=True)
    texto = models.CharField(max_length=500)

    class Meta:
        db_table = "observacion"
        verbose_name = "observación"
        verbose_name_plural = "observaciones"
        ordering = ["fecha_hora", "id"]
        indexes = [models.Index(fields=["inspeccion"], name="observacion_inspeccion_idx")]

    def __str__(self):
        return f"Observación {self.pk} sobre inspección {self.inspeccion_id}"
