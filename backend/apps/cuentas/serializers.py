"""Validación de los datos de inicio de sesión, usuarios y claves."""

from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.core.permisos import capacidades_de
from apps.cuentas.models import Rol, Usuario


class RolSerializer(serializers.ModelSerializer):
    class Meta:
        model = Rol
        fields = ["codigo", "nombre", "descripcion"]


class InicioSesionSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=50, trim_whitespace=True)
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)

    def validate_username(self, valor):
        return valor.lower()


class SesionSerializer(serializers.ModelSerializer):
    rol = RolSerializer(read_only=True)
    capacidades = serializers.SerializerMethodField()

    class Meta:
        model = Usuario
        fields = ["id", "username", "nombre", "rol", "capacidades"]

    def get_capacidades(self, usuario) -> list[str]:
        return capacidades_de(usuario)


class UsuarioSerializer(serializers.ModelSerializer):
    rol = RolSerializer(read_only=True)
    activo = serializers.BooleanField(source="is_active", read_only=True)
    ultimo_acceso = serializers.DateTimeField(source="last_login", read_only=True)

    class Meta:
        model = Usuario
        fields = ["id", "username", "nombre", "rol", "activo", "ultimo_acceso", "fecha_alta"]


def _validar_clave(clave: str, usuario: Usuario | None) -> None:
    try:
        password_validation.validate_password(clave, usuario)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(list(exc.messages)) from exc


class UsuarioCrearSerializer(serializers.Serializer):
    username = serializers.RegexField(
        r"^[a-z0-9._-]{3,50}$",
        max_length=50,
        error_messages={
            "invalid": (
                "El nombre de acceso solo admite minúsculas, números, punto, guion y guion bajo (3 a 50 caracteres)."
            )
        },
    )
    nombre = serializers.CharField(max_length=120)
    rol = serializers.SlugRelatedField(slug_field="codigo", queryset=Rol.objects.all())
    password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)
    password_confirmacion = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)

    def validate_username(self, valor):
        if Usuario.objects.filter(username__iexact=valor).exists():
            raise serializers.ValidationError("Ya existe un usuario con ese nombre de acceso")
        return valor

    def validate(self, datos):
        if datos["password"] != datos["password_confirmacion"]:
            raise serializers.ValidationError({"password_confirmacion": ["Las claves no coinciden"]})
        candidato = Usuario(username=datos["username"], nombre=datos["nombre"])
        try:
            _validar_clave(datos["password"], candidato)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"password": exc.detail}) from exc
        return datos


class UsuarioActualizarSerializer(serializers.Serializer):
    nombre = serializers.CharField(max_length=120, required=False)
    rol = serializers.SlugRelatedField(slug_field="codigo", queryset=Rol.objects.all(), required=False)


class EstablecerClaveSerializer(serializers.Serializer):
    password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)
    password_confirmacion = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)

    def validate(self, datos):
        if datos["password"] != datos["password_confirmacion"]:
            raise serializers.ValidationError({"password_confirmacion": ["Las claves no coinciden"]})
        try:
            _validar_clave(datos["password"], self.context.get("usuario"))
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"password": exc.detail}) from exc
        return datos
