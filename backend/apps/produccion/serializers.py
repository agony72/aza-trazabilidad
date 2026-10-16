"""Validación de los datos de lotes."""

from rest_framework import serializers

from apps.produccion.models import Lote
from apps.recetas.models import Receta


class LoteSerializer(serializers.ModelSerializer):
    receta = serializers.CharField(source="receta.nombre", read_only=True)
    receta_id = serializers.IntegerField(read_only=True)
    en_curso = serializers.BooleanField(read_only=True)
    total_batches = serializers.IntegerField(read_only=True, default=None)
    creado_por = serializers.CharField(source="creado_por.username", read_only=True, default=None)

    class Meta:
        model = Lote
        fields = [
            "id",
            "codigo",
            "receta",
            "receta_id",
            "fecha_inicio",
            "fecha_termino",
            "en_curso",
            "observacion",
            "total_batches",
            "creado_por",
        ]


class LoteCrearSerializer(serializers.Serializer):
    codigo = serializers.RegexField(
        r"^[A-Za-z0-9][A-Za-z0-9._-]{1,39}$",
        max_length=40,
        error_messages={"invalid": "El código de lote solo admite letras, números, punto, guion y guion bajo."},
    )
    receta = serializers.PrimaryKeyRelatedField(queryset=Receta.objects.all())
    fecha_inicio = serializers.DateTimeField(required=False)
    observacion = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class IniciarLoteSerializer(serializers.Serializer):
    """Lo que el operador indica al cambiar de orden: la receta y, si quiere, el código."""

    receta = serializers.PrimaryKeyRelatedField(
        queryset=Receta.objects.all(), error_messages={"required": "Seleccione la receta del lote"}
    )
    codigo = serializers.RegexField(
        r"^[A-Za-z0-9][A-Za-z0-9._-]{1,39}$",
        max_length=40,
        required=False,
        allow_blank=True,
        default="",
        error_messages={"invalid": "El código de lote solo admite letras, números, punto, guion y guion bajo."},
    )
    observacion = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
