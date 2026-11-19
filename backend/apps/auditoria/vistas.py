"""API de solo lectura para consultar la bitácora."""

from datetime import datetime, time, timedelta

from django.utils import timezone
from rest_framework import mixins, serializers, viewsets

from apps.auditoria.models import Accion, RegistroAuditoria
from apps.auditoria.servicios import registrar
from apps.core.permisos import Capacidad, TieneCapacidad


class RegistroAuditoriaSerializer(serializers.ModelSerializer):
    usuario = serializers.CharField(source="usuario.username", default=None)
    accion_texto = serializers.CharField(source="get_accion_display")

    class Meta:
        model = RegistroAuditoria
        fields = [
            "id",
            "fecha_hora",
            "usuario",
            "actor_descripcion",
            "accion",
            "accion_texto",
            "entidad",
            "id_entidad",
            "valor_anterior",
            "valor_nuevo",
            "origen_ip",
            "detalle",
        ]
        read_only_fields = fields


class FiltroAuditoriaSerializer(serializers.Serializer):
    desde = serializers.DateField(required=False)
    hasta = serializers.DateField(required=False)
    usuario = serializers.RegexField(r"^[a-z0-9._-]{1,50}$", required=False)
    entidad = serializers.RegexField(r"^[a-z_]{1,40}$", required=False)
    accion = serializers.ChoiceField(choices=Accion.choices, required=False)

    def validate(self, datos):
        if datos.get("desde") and datos.get("hasta") and datos["desde"] > datos["hasta"]:
            raise serializers.ValidationError({"desde": ["La fecha de inicio no puede ser posterior a la de término"]})
        return datos


class RegistroAuditoriaViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Solo lectura, y cada consulta queda a su vez registrada."""

    permission_classes = [TieneCapacidad]
    capacidad = Capacidad.BITACORA_AUDITORIA
    serializer_class = RegistroAuditoriaSerializer

    def get_queryset(self):
        entrada = FiltroAuditoriaSerializer(data=self.request.query_params)
        entrada.is_valid(raise_exception=True)
        filtros = entrada.validated_data
        consulta = RegistroAuditoria.objects.select_related("usuario").order_by("-fecha_hora", "-id")
        if desde := filtros.get("desde"):
            consulta = consulta.filter(fecha_hora__gte=timezone.make_aware(datetime.combine(desde, time.min)))
        if hasta := filtros.get("hasta"):
            fin = timezone.make_aware(datetime.combine(hasta + timedelta(days=1), time.min))
            consulta = consulta.filter(fecha_hora__lt=fin)
        if usuario := filtros.get("usuario"):
            consulta = consulta.filter(usuario__username=usuario)
        if entidad := filtros.get("entidad"):
            consulta = consulta.filter(entidad=entidad)
        if accion := filtros.get("accion"):
            consulta = consulta.filter(accion=accion)
        self.filtros_texto = {k: str(v) for k, v in filtros.items()}
        return consulta

    def list(self, request, *args, **kwargs):
        respuesta = super().list(request, *args, **kwargs)
        registrar(Accion.CONSULTA_BITACORA, "auditoria", request=request, despues=self.filtros_texto or None)
        return respuesta
