"""API de la pantalla de planta, los indicadores y el estado de los equipos."""

from datetime import datetime, time, timedelta

from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permisos import Capacidad, TieneCapacidad
from apps.core.turnos import codigos_turno
from apps.cuentas.models import Rol
from apps.inspecciones.dominio import Estado
from apps.monitoreo import servicios
from apps.recetas.models import Receta

MSG_FECHAS = "La fecha de inicio no puede ser posterior a la de término"
MAX_DIAS_PERIODO = 366


class VigenteVista(APIView):
    """La pantalla de planta la consulta cada pocos segundos."""

    permission_classes = [TieneCapacidad]
    capacidad = Capacidad.RESULTADO_VIGENTE

    @extend_schema(summary="Resultado vigente, tendencia y alertas de planta", responses=OpenApiTypes.OBJECT)
    def get(self, request, version=None):
        return Response(servicios.resultado_vigente())


class TurnoVista(APIView):
    """Resultados del turno en curso, para que el operador revise lo que pasó en su turno."""

    permission_classes = [TieneCapacidad]
    capacidad = Capacidad.RESULTADO_VIGENTE

    @extend_schema(summary="Resultados del turno en curso", responses=OpenApiTypes.OBJECT)
    def get(self, request, version=None):
        return Response(servicios.resultados_del_turno())


class PeriodoSerializer(serializers.Serializer):
    desde = serializers.DateField(required=False)
    hasta = serializers.DateField(required=False)
    receta = serializers.IntegerField(required=False, min_value=1)
    turno = serializers.ChoiceField(choices=[], required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["turno"].choices = codigos_turno()

    def validate(self, datos):
        hoy = timezone.localdate()
        datos.setdefault("hasta", hoy)
        datos.setdefault("desde", datos["hasta"] - timedelta(days=6))
        if datos["desde"] > datos["hasta"]:
            raise serializers.ValidationError({"desde": [MSG_FECHAS]})
        if (datos["hasta"] - datos["desde"]).days > MAX_DIAS_PERIODO:
            raise serializers.ValidationError({"desde": ["El período no puede superar un año"]})
        return datos


class IndicadoresVista(APIView):
    """Tasa de aprobación, desviación y volumen por día, turno y receta en un período."""

    permission_classes = [TieneCapacidad]
    capacidad = Capacidad.INDICADORES

    @extend_schema(summary="Indicadores de un período", parameters=[PeriodoSerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request, version=None):
        entrada = PeriodoSerializer(data=request.query_params)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data
        desde = timezone.make_aware(datetime.combine(datos["desde"], time.min))
        hasta = timezone.make_aware(datetime.combine(datos["hasta"] + timedelta(days=1), time.min))
        return Response(servicios.indicadores(desde, hasta, datos.get("receta"), datos.get("turno")))


class EstadoCapturaVista(APIView):
    """Estado de los equipos de captura: último contacto y cola local de envíos."""

    permission_classes = [TieneCapacidad]
    capacidad = Capacidad.ESTADO_CAPTURA

    @extend_schema(summary="Estado de los equipos de captura", responses=OpenApiTypes.OBJECT)
    def get(self, request, version=None):
        return Response(servicios.estado_equipos())


class CatalogosVista(APIView):
    """Listas para los filtros de pantalla. No contiene información sensible."""

    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Listas para los filtros", responses=OpenApiTypes.OBJECT)
    def get(self, request, version=None):
        return Response(
            {
                "estados": [{"codigo": e.value, "nombre": e.label} for e in Estado],
                "turnos": codigos_turno(),
                "recetas": list(Receta.objects.order_by("nombre").values("id", "nombre", "activa")),
                "roles": list(Rol.objects.values("codigo", "nombre")),
            }
        )
