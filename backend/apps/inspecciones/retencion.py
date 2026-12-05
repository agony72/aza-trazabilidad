"""
Políticas de retención independientes (Ley N.º 21.719).

- La evidencia visual se elimina después de RETENCION_EVIDENCIA_DIAS.
- La identidad del operador se desvincula después de RETENCION_IDENTIDAD_OPERADOR_DIAS.
- El resultado de la inspección (ángulo, estado, límites, lote) no se borra nunca.
"""

from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from apps.auditoria.models import Accion
from apps.auditoria.servicios import registrar
from apps.inspecciones import evidencia
from apps.inspecciones.models import Inspeccion


@dataclass
class ResumenRetencion:
    evidencias_eliminadas: int
    operadores_desvinculados: int


def aplicar(ahora=None, *, simular: bool = False) -> ResumenRetencion:
    ahora = ahora or timezone.now()
    limite_evidencia = ahora - timedelta(days=settings.AZA["RETENCION_EVIDENCIA_DIAS"])
    limite_operador = ahora - timedelta(days=settings.AZA["RETENCION_IDENTIDAD_OPERADOR_DIAS"])

    vencidas = Inspeccion.objects.filter(
        fecha_hora__lt=limite_evidencia, uri_evidencia__isnull=False, evidencia_eliminada_en__isnull=True
    )
    con_operador = Inspeccion.objects.filter(fecha_hora__lt=limite_operador, operador__isnull=False)

    # Con simular solo se cuenta lo que se borraría, para revisarlo antes de correrlo de verdad.
    if simular:
        return ResumenRetencion(vencidas.count(), con_operador.count())

    eliminadas = 0
    # Se recorre de a 500 para no cargar en memoria todas las inspecciones vencidas.
    for inspeccion in vencidas.iterator(chunk_size=500):
        evidencia.eliminar_por_retencion(inspeccion)
        eliminadas += 1
    # Solo se quita el nombre del operador; el resultado de la inspección se mantiene.
    desvinculados = con_operador.actualizar_columnas_permitidas(operador=None)

    if eliminadas or desvinculados:
        registrar(
            Accion.RETENCION,
            "inspeccion",
            actor_descripcion="tarea programada",
            despues={"evidencias_eliminadas": eliminadas, "operadores_desvinculados": desvinculados},
        )
    return ResumenRetencion(eliminadas, desvinculados)
