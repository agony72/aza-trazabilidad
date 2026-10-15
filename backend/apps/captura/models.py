"""Equipos de captura (los PC de planta) y su estado de conexión."""

from django.db import models


class EquipoCaptura(models.Model):
    """
    PC de planta que envía los resultados de la cámara.

    Se autentica con su propia clave de servicio, distinta a la de cualquier persona y que
    se puede revocar. La clave completa se muestra una sola vez, al emitirla.
    """

    nombre = models.CharField(max_length=60, unique=True)
    descripcion = models.CharField(max_length=200, blank=True)
    prefijo_clave = models.CharField(max_length=16, unique=True, null=True, blank=True)
    hash_clave = models.CharField(max_length=64, blank=True)
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    clave_emitida_en = models.DateTimeField(null=True, blank=True)
    revocado_en = models.DateTimeField(null=True, blank=True)
    # Estado informado por el agente de planta.
    ultimo_contacto = models.DateTimeField(null=True, blank=True)
    ultimo_resultado = models.DateTimeField(null=True, blank=True)
    pendientes_envio = models.PositiveIntegerField(default=0)
    capacidad_cola = models.PositiveIntegerField(null=True, blank=True)
    version_agente = models.CharField(max_length=30, blank=True)

    class Meta:
        db_table = "equipo_captura"
        verbose_name = "equipo de captura"
        verbose_name_plural = "equipos de captura"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre

    @property
    def porcentaje_cola(self) -> int | None:
        if not self.capacidad_cola:
            return None
        return round(100 * self.pendientes_envio / self.capacidad_cola)


class PrincipalServicio:
    """Identidad de una solicitud autenticada con credencial de servicio."""

    is_authenticated = True
    is_anonymous = False
    is_active = True
    is_staff = False
    is_superuser = False
    codigo_rol = None  # nunca coincide con un perfil humano de la matriz

    def __init__(self, equipo: EquipoCaptura):
        self.equipo = equipo
        self.pk = None
        self.username = f"equipo:{equipo.nombre}"

    def __str__(self):
        return self.username
