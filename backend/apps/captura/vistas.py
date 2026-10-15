"""API de equipos de captura: el administrador los registra y les emite o revoca la clave."""

from django.db import transaction
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.auditoria.models import Accion
from apps.auditoria.servicios import registrar
from apps.captura import credenciales
from apps.captura.models import EquipoCaptura
from apps.core.permisos import Capacidad, TieneCapacidad


class EquipoSerializer(serializers.ModelSerializer):
    porcentaje_cola = serializers.IntegerField(read_only=True)
    tiene_clave = serializers.SerializerMethodField()

    class Meta:
        model = EquipoCaptura
        fields = [
            "id",
            "nombre",
            "descripcion",
            "activo",
            "tiene_clave",
            "prefijo_clave",
            "clave_emitida_en",
            "revocado_en",
            "ultimo_contacto",
            "ultimo_resultado",
            "pendientes_envio",
            "capacidad_cola",
            "porcentaje_cola",
            "version_agente",
            "creado_en",
        ]
        read_only_fields = [f for f in fields if f not in {"nombre", "descripcion"}]

    def get_tiene_clave(self, equipo) -> bool:
        return bool(equipo.hash_clave)


class EquipoViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    """
    Credenciales del sistema de captura. La clave se muestra una sola vez,
    al emitirla; después solo queda su prefijo para identificarla.
    """

    permission_classes = [TieneCapacidad]
    capacidad = Capacidad.ADMINISTRAR_EQUIPOS
    serializer_class = EquipoSerializer
    queryset = EquipoCaptura.objects.order_by("nombre")

    @transaction.atomic
    def perform_create(self, serializer):
        equipo = serializer.save()
        registrar(Accion.ALTA, "equipo_captura", equipo.pk, request=self.request, despues={"nombre": equipo.nombre})

    @action(detail=True, methods=["post"], url_path="emitir-clave")
    def emitir_clave(self, request, pk=None, version=None):
        equipo = self.get_object()
        clave = credenciales.emitir_clave(equipo, autor=request.user, request=request)
        cuerpo = EquipoSerializer(equipo).data
        cuerpo["clave"] = clave
        cuerpo["aviso"] = "Copie la clave ahora: no se volverá a mostrar."
        respuesta = Response(cuerpo, status=status.HTTP_201_CREATED)
        respuesta["Cache-Control"] = "no-store"
        return respuesta

    @action(detail=True, methods=["post"])
    def revocar(self, request, pk=None, version=None):
        equipo = self.get_object()
        credenciales.revocar(equipo, autor=request.user, request=request)
        return Response(EquipoSerializer(equipo).data)
