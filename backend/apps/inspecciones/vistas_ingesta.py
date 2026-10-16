"""
Interfaz de programación para el sistema de captura.

Estas rutas solo aceptan la credencial de servicio: una sesión de usuario
no sirve aquí, y la credencial de servicio no sirve en ninguna otra ruta.
"""

import time

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.captura.autenticacion import CredencialServicioAutenticacion, EsSistemaCaptura
from apps.captura.models import EquipoCaptura
from apps.core.excepciones import ErrorNegocio
from apps.inspecciones import evidencia, servicios
from apps.inspecciones.models import Inspeccion
from apps.inspecciones.serializers import EstadoAgenteSerializer, IngestaSerializer
from apps.produccion.models import Lote
from apps.produccion.servicios import lote_en_curso
from apps.recetas.servicios import version_vigente


class VistaIngesta(APIView):
    authentication_classes = [CredencialServicioAutenticacion]
    permission_classes = [EsSistemaCaptura]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ingesta"

    @property
    def equipo(self) -> EquipoCaptura:
        return self.request.user.equipo


class RegistrarInspeccionVista(VistaIngesta):
    """POST /ingesta/inspecciones/ — 201 si es nueva, 200 si es reenvío (idempotente)."""

    @extend_schema(
        summary="Registrar un resultado de inspección",
        request=IngestaSerializer,
        responses={201: OpenApiTypes.OBJECT, 200: OpenApiTypes.OBJECT},
    )
    def post(self, request, version=None):
        inicio = time.perf_counter()
        entrada = IngestaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        resultado = servicios.registrar_resultado(entrada.validated_data, self.equipo)
        inspeccion = resultado.inspeccion
        cuerpo = {
            "id": inspeccion.pk,
            "estado": inspeccion.estado,
            "reenvio": resultado.reenvio,
            "limite_min_aplicado": inspeccion.limite_min_aplicado,
            "limite_max_aplicado": inspeccion.limite_max_aplicado,
        }
        respuesta = Response(cuerpo, status=status.HTTP_200_OK if resultado.reenvio else status.HTTP_201_CREATED)
        respuesta["Server-Timing"] = f"ingesta;dur={(time.perf_counter() - inicio) * 1000:.1f}"
        return respuesta


class EvidenciaInspeccionVista(VistaIngesta):
    """POST /ingesta/inspecciones/<id>/evidencia/ — multipart con el campo `imagen`."""

    parser_classes = [MultiPartParser]

    @extend_schema(
        summary="Adjuntar la imagen diagnóstica",
        request={
            "multipart/form-data": {"type": "object", "properties": {"imagen": {"type": "string", "format": "binary"}}}
        },
        responses={201: OpenApiTypes.OBJECT},
    )
    def post(self, request, pk, version=None):
        inspeccion = Inspeccion.objects.filter(pk=pk, equipo=self.equipo).first()
        if inspeccion is None:
            raise ErrorNegocio("La inspección no existe o no pertenece a este equipo", "inspeccion_inexistente", 404)
        archivo = request.FILES.get("imagen")
        if archivo is None:
            raise ErrorNegocio("Falta el campo obligatorio (imagen)", "validacion")
        ruta = evidencia.guardar_evidencia(inspeccion, archivo)
        return Response({"id": inspeccion.pk, "evidencia": ruta}, status=status.HTTP_201_CREATED)


class EstadoAgenteVista(VistaIngesta):
    """POST /ingesta/estado/ — el agente informa su cola local de pendientes."""

    @extend_schema(summary="Informar el estado de la cola local", request=EstadoAgenteSerializer, responses={204: None})
    def post(self, request, version=None):
        entrada = EstadoAgenteSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data
        EquipoCaptura.objects.filter(pk=self.equipo.pk).update(
            pendientes_envio=datos["pendientes"],
            capacidad_cola=datos.get("capacidad", self.equipo.capacidad_cola),
            version_agente=datos.get("version_agente", self.equipo.version_agente),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class RecetaVigenteVista(VistaIngesta):
    """GET /ingesta/lotes/<codigo>/receta-vigente/ — receta activa para un lote."""

    @extend_schema(summary="Receta vigente de un lote", responses=OpenApiTypes.OBJECT)
    def get(self, request, codigo, version=None):
        lote = Lote.objects.select_related("receta").filter(codigo__iexact=codigo[:40]).first()
        if lote is None:
            raise ErrorNegocio("El lote indicado no está registrado", "lote_no_registrado", 404)
        return Response(_lote_y_receta(lote))


class LoteEnCursoVista(VistaIngesta):
    """GET /ingesta/lote-en-curso/ — el lote que el operador dejó en curso y su tolerancia."""

    @extend_schema(summary="Lote en curso de la línea", responses=OpenApiTypes.OBJECT)
    def get(self, request, version=None):
        lote = lote_en_curso()
        if lote is None:
            raise ErrorNegocio("No hay un lote en curso", "sin_lote_en_curso", 404)
        return Response(_lote_y_receta(lote))


def _lote_y_receta(lote: Lote) -> dict:
    vigente = version_vigente(lote.receta)
    return {
        "lote": lote.codigo,
        "receta": lote.receta.nombre,
        "version": vigente.numero_version if vigente else None,
        "limite_min": vigente.limite_min if vigente else None,
        "limite_max": vigente.limite_max if vigente else None,
    }
