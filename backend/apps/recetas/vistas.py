"""API de recetas: el supervisor las consulta y el administrador las crea y versiona."""

from django.db.models import Count, Prefetch
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.permisos import Capacidad, TieneCapacidad
from apps.recetas import servicios
from apps.recetas.models import Receta, VersionReceta
from apps.recetas.serializers import (
    NuevaVersionSerializer,
    RecetaActualizarSerializer,
    RecetaCrearSerializer,
    RecetaDetalleSerializer,
    RecetaSerializer,
)


class RecetaViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """
    El supervisor consulta; solo el administrador crea, versiona y
    desactiva. No existe borrado: una receta con historial solo se desactiva.
    """

    permission_classes = [TieneCapacidad]
    capacidades = {
        "GET": Capacidad.CONSULTAR_RECETAS,
        "POST": Capacidad.ADMINISTRAR_RECETAS,
        "PATCH": Capacidad.ADMINISTRAR_RECETAS,
    }
    serializer_class = RecetaSerializer

    @staticmethod
    def con_versiones():
        return (
            Receta.objects.annotate(total_versiones=Count("versiones"))
            .prefetch_related(Prefetch("versiones", queryset=VersionReceta.objects.select_related("autor")))
            .order_by("nombre")
        )

    def get_queryset(self):
        consulta = self.con_versiones()
        if (activa := self.request.query_params.get("activa")) in {"true", "false"}:
            consulta = consulta.filter(activa=activa == "true")
        return consulta

    def retrieve(self, request, *args, **kwargs):
        receta = self.get_object()
        versiones = (
            receta.versiones.select_related("autor")
            .annotate(total_inspecciones=Count("inspecciones"))
            .order_by("-numero_version")
        )
        return Response(RecetaDetalleSerializer(receta, context={"versiones": versiones}).data)

    def create(self, request, *args, **kwargs):
        entrada = RecetaCrearSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        receta = servicios.crear_receta(**entrada.validated_data, autor=request.user, request=request)
        return Response(RecetaSerializer(self.con_versiones().get(pk=receta.pk)).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        receta = self.get_object()
        entrada = RecetaActualizarSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        servicios.actualizar_descripcion(
            receta=receta, descripcion=entrada.validated_data["descripcion"], autor=request.user, request=request
        )
        return Response(RecetaSerializer(self.con_versiones().get(pk=receta.pk)).data)

    @action(detail=True, methods=["get"])
    def impacto(self, request, pk=None, version=None):
        """Para el diálogo de confirmación: inspecciones evaluadas con la versión que se cerrará."""
        receta = self.get_object()
        vigente = servicios.version_vigente(receta)
        return Response(
            {
                "version_vigente": vigente.numero_version if vigente else None,
                "inspecciones_evaluadas": servicios.inspecciones_evaluadas_con(vigente) if vigente else 0,
            }
        )

    @action(detail=True, methods=["post"], url_path="nueva-version")
    def nueva_version(self, request, pk=None, version=None):
        entrada = NuevaVersionSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        servicios.crear_nueva_version(
            receta=self.get_object(), **entrada.validated_data, autor=request.user, request=request
        )
        return self.retrieve(request, pk=pk)

    @action(detail=True, methods=["post"])
    def desactivar(self, request, pk=None, version=None):
        receta = servicios.cambiar_estado_receta(
            receta=self.get_object(), activa=False, autor=request.user, request=request
        )
        return Response(RecetaSerializer(self.con_versiones().get(pk=receta.pk)).data)

    @action(detail=True, methods=["post"])
    def reactivar(self, request, pk=None, version=None):
        receta = servicios.cambiar_estado_receta(
            receta=self.get_object(), activa=True, autor=request.user, request=request
        )
        return Response(RecetaSerializer(self.con_versiones().get(pk=receta.pk)).data)
