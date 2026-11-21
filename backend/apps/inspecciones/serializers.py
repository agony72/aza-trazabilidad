"""Validación de los datos que llegan de la planta y formato de las inspecciones en la API."""

from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.inspecciones.dominio import Confianza
from apps.inspecciones.models import Inspeccion


class InspeccionSerializer(serializers.ModelSerializer):
    """Fila del histórico."""

    numero_gatillo = serializers.IntegerField(source="batch.numero_gatillo")
    turno = serializers.CharField(source="batch.turno")
    lote = serializers.CharField(source="batch.lote.codigo")
    receta = serializers.CharField(source="batch.lote.receta.nombre")
    version_receta = serializers.IntegerField(source="version_receta.numero_version", default=None)
    estado_texto = serializers.CharField(source="get_estado_display")

    class Meta:
        model = Inspeccion
        fields = [
            "id",
            "fecha_hora",
            "numero_gatillo",
            "turno",
            "lote",
            "receta",
            "version_receta",
            "angulo_salida",
            "limite_min_aplicado",
            "limite_max_aplicado",
            "estado",
            "estado_texto",
        ]
        read_only_fields = fields


class ObservacionSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    autor = serializers.CharField(source="autor.nombre", read_only=True)
    fecha_hora = serializers.DateTimeField(read_only=True)
    texto = serializers.CharField(max_length=500, min_length=3, trim_whitespace=True)


class EventoResumenSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    fecha_hora = serializers.DateTimeField()
    severidad = serializers.CharField()
    mensaje = serializers.CharField()
    atendido = serializers.BooleanField()


class InspeccionDetalleSerializer(InspeccionSerializer):
    """Detalle de una inspección: todos los campos, límites aplicados y evidencia."""

    operador = serializers.CharField(source="operador.nombre", default=None)
    equipo = serializers.CharField(source="equipo.nombre", default=None)
    evidencia = serializers.SerializerMethodField()
    observaciones = ObservacionSerializer(many=True)
    eventos = serializers.SerializerMethodField()

    class Meta(InspeccionSerializer.Meta):
        fields = [
            *InspeccionSerializer.Meta.fields,
            "operador",
            "equipo",
            "confianza_angulo",
            "confianza_salida",
            "total_frames",
            "frame_angulo",
            "metricas",
            "recibida_en",
            "evidencia",
            "observaciones",
            "eventos",
        ]
        read_only_fields = fields

    @extend_schema_field(EventoResumenSerializer(many=True))
    def get_eventos(self, inspeccion):
        # Del más antiguo al más reciente, como se leen en el detalle; usa los eventos ya precargados.
        eventos = sorted(inspeccion.eventos.all(), key=lambda evento: (evento.fecha_hora, evento.id))
        return EventoResumenSerializer(eventos, many=True).data

    def get_evidencia(self, inspeccion) -> dict:
        if inspeccion.evidencia_eliminada_en:
            fecha = timezone.localtime(inspeccion.evidencia_eliminada_en).strftime("%d-%m-%Y")
            return {
                "disponible": False,
                "mensaje": f"Evidencia visual no disponible: eliminada por política de retención el {fecha}",
            }
        if inspeccion.uri_evidencia:
            return {"disponible": True, "mensaje": None}
        return {"disponible": False, "mensaje": "La inspección no tiene evidencia visual asociada"}


# Ingesta desde el sistema de captura


def campo_obligatorio(campo: str) -> dict:
    mensaje = f"Falta el campo obligatorio ({campo})"
    return {"required": mensaje, "null": mensaje, "blank": mensaje}


MSG_ANGULO = "El ángulo de salida debe estar entre 0 y 360 grados"
MSG_FECHA_FUTURA = "La fecha de la inspección no puede ser futura"
MSG_SIN_HUSO = "La fecha debe incluir el huso horario (ISO 8601)"


class IngestaSerializer(serializers.Serializer):
    """
    Contrato de la interfaz de ingesta v1. Es estricto: un campo desconocido
    se rechaza en vez de ignorarse, para detectar a tiempo un cambio en el
    formato que envía la planta.
    """

    numero_gatillo = serializers.IntegerField(
        min_value=0, max_value=2_147_483_647, error_messages=campo_obligatorio("numero_gatillo")
    )
    fecha_hora = serializers.DateTimeField(error_messages={**campo_obligatorio("fecha_hora"), "invalid": MSG_SIN_HUSO})
    # Opcional: si la planta no lo informa, el servidor usa el lote que estaba en curso
    # a la hora de la medición.
    codigo_lote = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")
    receta = serializers.CharField(max_length=60, required=False, allow_blank=True)
    # La cámara entrega el ángulo con más decimales; se guarda redondeado a centésimas.
    # Es obligatorio enviarlo, pero puede ser nulo: la cámara no logró medir y el
    # batch queda registrado como no concluyente en vez de perderse.
    angulo_salida = serializers.DecimalField(
        max_digits=None,
        decimal_places=None,
        allow_null=True,
        error_messages={**campo_obligatorio("angulo_salida"), "invalid": MSG_ANGULO},
    )
    confianza_angulo = serializers.ChoiceField(choices=Confianza.choices, required=False, allow_blank=True)
    confianza_salida = serializers.ChoiceField(choices=Confianza.choices, required=False, allow_blank=True)
    total_frames = serializers.IntegerField(min_value=1, max_value=10_000, required=False, allow_null=True)
    frame_angulo = serializers.IntegerField(min_value=0, max_value=10_000, required=False, allow_null=True)
    operador = serializers.CharField(max_length=50, required=False, allow_blank=True)
    metricas = serializers.JSONField(required=False)

    def to_internal_value(self, data):
        if isinstance(data, dict):
            desconocidos = set(data) - set(self.fields)
            if desconocidos:
                raise serializers.ValidationError(
                    {campo: ["Campo no reconocido por la interfaz v1"] for campo in sorted(desconocidos)}
                )
            for campo in ("confianza_angulo", "confianza_salida"):
                if isinstance(data.get(campo), str):
                    data = {**data, campo: normalizar_confianza(data[campo])}
        return super().to_internal_value(data)

    def validate_fecha_hora(self, valor):
        entrada = self.initial_data.get("fecha_hora", "")
        if isinstance(entrada, str) and not tiene_huso(entrada):
            raise serializers.ValidationError(MSG_SIN_HUSO)
        holgura = settings.AZA["TOLERANCIA_RELOJ_SEGUNDOS"]
        if valor > timezone.now() + timedelta(seconds=holgura):
            raise serializers.ValidationError(MSG_FECHA_FUTURA)
        return valor

    def validate_angulo_salida(self, valor):
        if valor is None:
            return None
        if not (Decimal("0") <= valor <= Decimal("360")):
            raise serializers.ValidationError(MSG_ANGULO)
        return valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def validate_metricas(self, valor):
        if not isinstance(valor, dict):
            raise serializers.ValidationError("Las métricas deben ser un objeto JSON")
        if len(str(valor)) > 16_384:
            raise serializers.ValidationError("Las métricas superan el tamaño máximo de 16 KB")
        return valor


def normalizar_confianza(texto: str) -> str:
    """
    El sistema de captura informa la confianza con detalle. La de la salida llega
    como "ALTA (2/3)", "MEDIA (solo D)", "BAJA (solo C)" o "NO DETECTADO"; la del
    ángulo, como "ALTA", "MEDIA", "SIN_SENAL", "SIN_CIRCULO" o "SIN_FONDO_PREVIO".
    Se conserva el nivel; una detección fallida cuenta como confianza baja.
    """
    limpio = texto.strip().lower()
    if not limpio:
        return ""
    if limpio.startswith(("no detectado", "sin_", "sin ")):
        return Confianza.BAJA
    return limpio.split()[0]


def tiene_huso(texto: str) -> bool:
    texto = texto.strip()
    if texto.endswith(("Z", "z")):
        return True
    cola = texto[-6:]
    return len(cola) == 6 and cola[0] in "+-" and cola[3] == ":"


class EstadoAgenteSerializer(serializers.Serializer):
    pendientes = serializers.IntegerField(min_value=0, max_value=10_000_000)
    capacidad = serializers.IntegerField(min_value=1, max_value=10_000_000, required=False)
    version_agente = serializers.CharField(max_length=30, required=False, allow_blank=True)
