"""
API de lotes. El supervisor los consulta y el administrador los crea y cierra.
Desde la pantalla de planta, cualquier perfil puede cambiar el lote en curso.
"""

from django.db.models import Count
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.excepciones import ErrorNegocio
from apps.core.permisos import Capacidad, TieneCapacidad
from apps.produccion import servicios
from apps.produccion.models import Lote
from apps.produccion.serializers import IniciarLoteSerializer, LoteCrearSerializer, LoteSerializer


class LoteViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """El supervisor consulta; el administrador registra y cierra lotes."""

    permission_classes = [TieneCapacidad]
    capacidades = {"GET": Capacidad.CONSULTAR_LOTES, "POST": Capacidad.ADMINISTRAR_LOTES}
    serializer_class = LoteSerializer

    @staticmethod
    def con_totales():
        return (
            Lote.objects.select_related("receta", "creado_por")
            .annotate(total_batches=Count("batches"))
            .order_by("-fecha_inicio")
        )

    def get_queryset(self):
        consulta = self.con_totales()
        params = self.request.query_params
        if codigo := params.get("codigo", "").strip()[:40]:
            consulta = consulta.filter(codigo__icontains=codigo)
        if (receta := params.get("receta", "")).isdigit():
            consulta = consulta.filter(receta_id=int(receta))
        if (en_curso := params.get("en_curso")) in {"true", "false"}:
            consulta = consulta.filter(fecha_termino__isnull=en_curso == "true")
        return consulta

    def create(self, request, *args, **kwargs):
        entrada = LoteCrearSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data
        if datos.get("fecha_inicio"):
            # Registro de un lote con fecha propia (por ejemplo, uno anterior al sistema).
            lote = servicios.crear_lote(**datos, autor=request.user, request=request)
        else:
            # Un lote que parte ahora reemplaza al que estaba en curso.
            datos.pop("fecha_inicio", None)
            lote = servicios.iniciar_lote(**datos, autor=request.user, request=request)
        return Response(LoteSerializer(self.con_totales().get(pk=lote.pk)).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def cerrar(self, request, pk=None, version=None):
        lote = servicios.cerrar_lote(lote=self.get_object(), autor=request.user, request=request)
        return Response(LoteSerializer(self.con_totales().get(pk=lote.pk)).data)


def datos_lote(lote) -> dict:
    return LoteSerializer(Lote.objects.select_related("receta", "creado_por").get(pk=lote.pk)).data


class LoteEnCursoVista(APIView):
    """
    GET: el lote en curso de la línea (o nulo).
    POST: inicia un lote nuevo; el que estaba en curso se cierra en el mismo instante.
    """

    permission_classes = [TieneCapacidad]
    capacidades = {"GET": Capacidad.RESULTADO_VIGENTE, "POST": Capacidad.GESTIONAR_LOTE_EN_CURSO}

    @extend_schema(summary="Lote en curso", responses={200: LoteSerializer})
    def get(self, request, version=None):
        lote = servicios.lote_en_curso()
        return Response(datos_lote(lote) if lote else None)

    @extend_schema(summary="Iniciar un lote nuevo", request=IniciarLoteSerializer, responses={201: LoteSerializer})
    def post(self, request, version=None):
        entrada = IniciarLoteSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        lote = servicios.iniciar_lote(**entrada.validated_data, autor=request.user, request=request)
        return Response(datos_lote(lote), status=status.HTTP_201_CREATED)


class CerrarLoteEnCursoVista(APIView):
    """POST: cierra el lote en curso sin abrir otro (por ejemplo, al detener la línea)."""

    permission_classes = [TieneCapacidad]
    capacidad = Capacidad.GESTIONAR_LOTE_EN_CURSO

    @extend_schema(summary="Cerrar el lote en curso", request=None, responses={200: LoteSerializer})
    def post(self, request, version=None):
        lote = servicios.lote_en_curso()
        if lote is None:
            raise ErrorNegocio("No hay un lote en curso", "sin_lote_en_curso", 404)
        lote = servicios.cerrar_lote(lote=lote, autor=request.user, request=request)
        return Response(datos_lote(lote))
