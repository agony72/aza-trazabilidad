"""API de alarmas: reglas (solo administrador) y eventos (consulta y atención)."""

from django.db import transaction
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.alarmas import motor
from apps.alarmas.models import Evento, ReglaAlarma
from apps.auditoria.models import Accion
from apps.auditoria.servicios import registrar
from apps.core.permisos import Capacidad, TieneCapacidad


class ReglaAlarmaSerializer(serializers.ModelSerializer):
    tipo_texto = serializers.CharField(source="get_tipo_display", read_only=True)
    parametro = serializers.IntegerField(
        min_value=2,
        max_value=50,
        error_messages={
            "min_value": "El parámetro debe estar entre 2 y 50",
            "max_value": "El parámetro debe estar entre 2 y 50",
        },
    )

    class Meta:
        model = ReglaAlarma
        fields = ["id", "nombre", "tipo", "tipo_texto", "parametro", "severidad", "activa"]


def valores(regla: ReglaAlarma) -> dict:
    return {
        "nombre": regla.nombre,
        "tipo": regla.tipo,
        "parametro": regla.parametro,
        "severidad": regla.severidad,
        "activa": regla.activa,
    }


class ReglaAlarmaViewSet(
    mixins.ListModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet
):
    """Una regla no se elimina: se desactiva para no perder sus eventos."""

    permission_classes = [TieneCapacidad]
    capacidad = Capacidad.CONFIGURAR_ALARMAS
    serializer_class = ReglaAlarmaSerializer
    queryset = ReglaAlarma.objects.order_by("nombre")
    # Sin DELETE a propósito: borrar una regla dejaría huérfanos sus eventos.
    http_method_names = ["get", "post", "patch"]

    @transaction.atomic
    def perform_create(self, serializer):
        regla = serializer.save()
        registrar(Accion.ALTA, "regla_alarma", regla.pk, request=self.request, despues=valores(regla))

    @transaction.atomic
    # Se guarda cómo estaba la regla antes del cambio para dejar el antes y el después en la bitácora.
    def perform_update(self, serializer):
        antes = valores(serializer.instance)
        regla = serializer.save()
        registrar(
            Accion.MODIFICACION, "regla_alarma", regla.pk, request=self.request, antes=antes, despues=valores(regla)
        )


class EventoSerializer(serializers.ModelSerializer):
    regla = serializers.CharField(source="regla.nombre")
    atendido_por = serializers.CharField(source="atendido_por.nombre", default=None)
    lote = serializers.CharField(source="inspeccion.batch.lote.codigo", default=None)

    class Meta:
        model = Evento
        fields = [
            "id",
            "fecha_hora",
            "regla",
            "severidad",
            "mensaje",
            "inspeccion",
            "lote",
            "atendido",
            "atendido_por",
            "atendido_en",
        ]
        read_only_fields = fields


class EventoViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Todos ven las alarmas; marcarlas como atendidas es del supervisor y el administrador."""

    permission_classes = [TieneCapacidad]
    capacidades = {"GET": Capacidad.CONSULTAR_EVENTOS, "POST": Capacidad.ATENDER_ALARMAS}
    serializer_class = EventoSerializer

    def get_queryset(self):
        # select_related trae la regla, el usuario y el lote en la misma consulta y evita una consulta por fila.
        consulta = Evento.objects.select_related("regla", "atendido_por", "inspeccion__batch__lote")
        if (atendido := self.request.query_params.get("atendido")) in {"true", "false"}:
            consulta = consulta.filter(atendido=atendido == "true")
        return consulta.order_by("-fecha_hora", "-id")

    @action(detail=True, methods=["post"])
    def atender(self, request, pk=None, version=None):
        evento = motor.atender(self.get_object(), request.user)
        return Response(EventoSerializer(evento).data, status=status.HTTP_200_OK)
