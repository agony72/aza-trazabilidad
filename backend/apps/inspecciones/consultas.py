"""
Consulta del histórico con filtros combinables.

Los filtros de la URL se validan con un serializador antes de llegar a la base, y el
filtrado usa solo el ORM, que siempre arma consultas parametrizadas. En ningún lado se
arma SQL con texto que escribe el usuario.
"""

from datetime import datetime, time, timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from apps.core.turnos import codigos_turno
from apps.inspecciones.dominio import Estado
from apps.inspecciones.models import Inspeccion

MSG_FECHAS = "La fecha de inicio no puede ser posterior a la de término"

ORDENES_PERMITIDOS = {
    "fecha": ("fecha_hora", "id"),
    "-fecha": ("-fecha_hora", "-id"),
    "angulo": ("angulo_salida", "id"),
    "-angulo": ("-angulo_salida", "-id"),
}


class FiltroHistoricoSerializer(serializers.Serializer):
    desde = serializers.DateField(required=False)
    hasta = serializers.DateField(required=False)
    lote = serializers.RegexField(r"^[A-Za-z0-9._-]{1,40}$", required=False, max_length=40)
    receta = serializers.IntegerField(required=False, min_value=1)
    estado = serializers.ListField(
        child=serializers.ChoiceField(choices=Estado.choices), required=False, allow_empty=True, max_length=4
    )
    turno = serializers.ChoiceField(choices=[], required=False)
    orden = serializers.ChoiceField(choices=list(ORDENES_PERMITIDOS), required=False, default="-fecha")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["turno"].choices = codigos_turno()

    def validate(self, datos):
        if datos.get("desde") and datos.get("hasta") and datos["desde"] > datos["hasta"]:
            raise serializers.ValidationError({"desde": [MSG_FECHAS]})
        return datos


def _inicio_dia(fecha):
    return timezone.make_aware(datetime.combine(fecha, time.min))


def filtrar(params) -> tuple:
    """
    Devuelve (queryset, filtros_aplicados, por_defecto). Sin ningún filtro se
    aplican los últimos siete días y se informa.
    """
    entrada = FiltroHistoricoSerializer(data=params)
    entrada.is_valid(raise_exception=True)
    filtros = entrada.validated_data

    claves = {"desde", "hasta", "lote", "receta", "estado", "turno"}
    por_defecto = not any(filtros.get(c) for c in claves)
    if por_defecto:
        dias = settings.AZA["HISTORICO_DIAS_POR_DEFECTO"]
        filtros["desde"] = timezone.localdate() - timedelta(days=dias - 1)

    consulta = Inspeccion.objects.select_related("batch__lote__receta", "version_receta", "operador").order_by(
        *ORDENES_PERMITIDOS[filtros["orden"]]
    )
    if desde := filtros.get("desde"):
        consulta = consulta.filter(fecha_hora__gte=_inicio_dia(desde))
    if hasta := filtros.get("hasta"):
        consulta = consulta.filter(fecha_hora__lt=_inicio_dia(hasta + timedelta(days=1)))
    if lote := filtros.get("lote"):
        consulta = consulta.filter(batch__lote__codigo__icontains=lote)
    if receta := filtros.get("receta"):
        consulta = consulta.filter(batch__lote__receta_id=receta)
    if estados := filtros.get("estado"):
        consulta = consulta.filter(estado__in=estados)
    if turno := filtros.get("turno"):
        consulta = consulta.filter(batch__turno=turno)
    return consulta, filtros, por_defecto


def describir_filtros(filtros: dict, por_defecto: bool) -> list[tuple[str, str]]:
    """Filtros legibles para el encabezado del archivo exportado."""
    filas = []
    if por_defecto:
        filas.append(("Filtro", f"Últimos {settings.AZA['HISTORICO_DIAS_POR_DEFECTO']} días (por defecto)"))
    for clave, etiqueta in [("desde", "Desde"), ("hasta", "Hasta"), ("lote", "Lote"), ("turno", "Turno")]:
        if filtros.get(clave):
            filas.append((etiqueta, str(filtros[clave])))
    if filtros.get("receta"):
        from apps.recetas.models import Receta

        nombre = Receta.objects.filter(pk=filtros["receta"]).values_list("nombre", flat=True).first()
        filas.append(("Receta", nombre or str(filtros["receta"])))
    if filtros.get("estado"):
        filas.append(("Estado", ", ".join(Estado(e).label for e in filtros["estado"])))
    filas.append(("Generado", timezone.localtime().strftime("%Y-%m-%d %H:%M:%S %Z")))
    return filas
