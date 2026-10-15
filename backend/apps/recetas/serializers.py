"""Validación de los datos de recetas y versiones."""

from decimal import Decimal

from rest_framework import serializers

from apps.recetas.models import Receta, VersionReceta

LIMITE = {
    "max_digits": 6,
    "decimal_places": 2,
    "min_value": Decimal("0"),
    "max_value": Decimal("360"),
    "error_messages": {
        "min_value": "Los límites deben estar entre 0 y 360 grados",
        "max_value": "Los límites deben estar entre 0 y 360 grados",
        "invalid": "Ingrese un número válido",
    },
}


class VersionRecetaSerializer(serializers.ModelSerializer):
    autor = serializers.CharField(source="autor.username", read_only=True)
    vigente = serializers.SerializerMethodField()
    inspecciones_evaluadas = serializers.IntegerField(source="total_inspecciones", read_only=True, default=None)

    class Meta:
        model = VersionReceta
        fields = [
            "id",
            "numero_version",
            "limite_min",
            "limite_max",
            "vigente_desde",
            "vigente_hasta",
            "vigente",
            "autor",
            "inspecciones_evaluadas",
        ]

    def get_vigente(self, version) -> bool:
        return version.vigente_hasta is None


class RecetaSerializer(serializers.ModelSerializer):
    version_vigente = serializers.SerializerMethodField()
    total_versiones = serializers.IntegerField(read_only=True, default=None)

    class Meta:
        model = Receta
        fields = ["id", "nombre", "descripcion", "activa", "creada_en", "version_vigente", "total_versiones"]

    def get_version_vigente(self, receta) -> dict | None:
        vigentes = [v for v in receta.versiones.all() if v.vigente_hasta is None]
        return VersionRecetaSerializer(vigentes[0]).data if vigentes else None


class RecetaDetalleSerializer(RecetaSerializer):
    versiones = serializers.SerializerMethodField()

    class Meta(RecetaSerializer.Meta):
        fields = [*RecetaSerializer.Meta.fields, "versiones"]

    def get_versiones(self, receta) -> list[dict]:
        return VersionRecetaSerializer(self.context["versiones"], many=True).data


class RecetaCrearSerializer(serializers.Serializer):
    nombre = serializers.CharField(max_length=60)
    descripcion = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    limite_min = serializers.DecimalField(**LIMITE)
    limite_max = serializers.DecimalField(**LIMITE)


class NuevaVersionSerializer(serializers.Serializer):
    limite_min = serializers.DecimalField(**LIMITE)
    limite_max = serializers.DecimalField(**LIMITE)


class RecetaActualizarSerializer(serializers.Serializer):
    descripcion = serializers.CharField(max_length=200, allow_blank=True)
