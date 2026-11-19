"""Usuarios y roles del sistema."""

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

from apps.core.roles import CodigoRol


class Rol(models.Model):
    """Perfil de acceso (entidad ROL del modelo de datos)."""

    codigo = models.CharField(max_length=20, choices=CodigoRol.choices, unique=True)
    nombre = models.CharField(max_length=30, unique=True)
    descripcion = models.CharField(max_length=120, blank=True)

    class Meta:
        db_table = "rol"
        verbose_name = "rol"
        verbose_name_plural = "roles"
        ordering = ["id"]

    def __str__(self):
        return self.nombre


class GestorUsuarios(BaseUserManager):
    use_in_migrations = True

    def crear(self, username, password, **campos):
        if not username:
            raise ValueError("El nombre de usuario es obligatorio.")
        usuario = self.model(username=self.model.normalize_username(username), **campos)
        usuario.set_password(password)
        usuario.full_clean(exclude=["password"])
        usuario.save(using=self._db)
        return usuario

    def create_user(self, username, password=None, **campos):
        campos.setdefault("is_staff", False)
        campos.setdefault("is_superuser", False)
        if "rol" not in campos and "rol_id" not in campos:
            campos["rol"] = Rol.objects.get(codigo=CodigoRol.OPERADOR)
        return self.crear(username, password, **campos)

    def create_superuser(self, username, password=None, **campos):
        campos.setdefault("is_staff", True)
        campos.setdefault("is_superuser", True)
        campos.setdefault("nombre", "Administrador del sistema")
        campos.setdefault("rol", Rol.objects.get(codigo=CodigoRol.ADMINISTRADOR))
        return self.crear(username, password, **campos)


class Usuario(AbstractBaseUser, PermissionsMixin):
    """
    Persona que usa el sistema (entidad USUARIO).

    No se borra nunca: se desactiva para conservar la trazabilidad de los
    registros que firmó. El contador de intentos fallidos y el bloqueo
    temporal los gestiona django-axes en su propia tabla.
    """

    username = models.CharField(
        "nombre de acceso",
        max_length=50,
        unique=True,
        validators=[
            RegexValidator(
                r"^[a-z0-9._-]{3,50}$",
                "El nombre de acceso solo admite minúsculas, números, punto, guion y guion bajo (3 a 50 caracteres).",
            )
        ],
    )
    nombre = models.CharField("nombre completo", max_length=120)
    # El índice de rol_id es usuario_rol_idx (en Meta); sin db_index=False Django crearía otro igual.
    rol = models.ForeignKey(Rol, on_delete=models.PROTECT, related_name="usuarios", db_index=False)
    is_active = models.BooleanField("activo", default=True)
    is_staff = models.BooleanField("acceso al admin de Django", default=False)
    fecha_alta = models.DateTimeField(default=timezone.now)
    clave_cambiada_en = models.DateTimeField(null=True, blank=True)

    objects = GestorUsuarios()

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = []

    class Meta:
        db_table = "usuario"
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"
        ordering = ["username"]
        indexes = [models.Index(fields=["rol"], name="usuario_rol_idx")]

    def __str__(self):
        return self.username

    @property
    def codigo_rol(self) -> str:
        return self.rol.codigo

    def set_password(self, raw_password):
        super().set_password(raw_password)
        self.clave_cambiada_en = timezone.now()
