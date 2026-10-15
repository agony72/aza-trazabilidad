"""API de lotes: el supervisor los consulta y el administrador los crea y cierra."""

from django.db.models import Count
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.permisos import Capacidad, TieneCapacidad
from apps.produccion import servicios
from apps.produccion.models import Lote
from apps.produccion.serializers import LoteCrearSerializer, LoteSerializer


class LoteViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """El supervisor consulta; el administrador registra y cierra lotes."""

    permission_classes = [TieneCapacidad]
    capacidades = {"GET": Capacidad.CONSULTAR_LOTES, "POST": Capacidad.ADMINISTRAR_LOTES}
    serializer_class = LoteSerializer

    def get_queryset(self):
        consulta = (
            Lote.objects.select_related("receta", "creado_por")
            .annotate(total_batches=Count("batches"))
            .order_by("-fecha_inicio")
        )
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
        lote = servicios.crear_lote(**entrada.validated_data, autor=request.user, request=request)
        return Response(LoteSerializer(self.get_queryset().get(pk=lote.pk)).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def cerrar(self, request, pk=None, version=None):
        lote = servicios.cerrar_lote(lote=self.get_object(), autor=request.user, request=request)
        return Response(LoteSerializer(self.get_queryset().get(pk=lote.pk)).data)
