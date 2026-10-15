"""Bitácora de auditoría. Los registros solo se agregan, nunca se editan ni se borran."""

from django.conf import settings
from django.db import models

from apps.core.inmutable import ModeloSoloAnexado


class Accion(models.TextChoices):
    INICIO_SESION = "INICIO_SESION", "Inicio de sesión"
    CIERRE_SESION = "CIERRE_SESION", "Cierre de sesión"
    CIERRE_INACTIVIDAD = "CIERRE_INACTIVIDAD", "Cierre automático de sesión"
    INTENTO_FALLIDO = "INTENTO_FALLIDO", "Intento de inicio de sesión fallido"
    BLOQUEO_CUENTA = "BLOQUEO_CUENTA", "Bloqueo de cuenta"
    ACCESO_DENEGADO = "ACCESO_DENEGADO", "Acceso denegado"
    ALTA = "ALTA", "Alta"
    MODIFICACION = "MODIFICACION", "Modificación"
    DESACTIVACION = "DESACTIVACION", "Desactivación"
    REACTIVACION = "REACTIVACION", "Reactivación"
    CAMBIO_ROL = "CAMBIO_ROL", "Cambio de rol"
    CAMBIO_CLAVE = "CAMBIO_CLAVE", "Cambio de clave"
    NUEVA_VERSION = "NUEVA_VERSION", "Nueva versión"
    EXPORTACION = "EXPORTACION", "Exportación"
    CONSULTA_BITACORA = "CONSULTA_BITACORA", "Consulta de la bitácora"
    EMISION_CREDENCIAL = "EMISION_CREDENCIAL", "Emisión de credencial de servicio"
    REVOCACION_CREDENCIAL = "REVOCACION_CREDENCIAL", "Revocación de credencial de servicio"
    CREDENCIAL_RECHAZADA = "CREDENCIAL_RECHAZADA", "Credencial de servicio rechazada"
    RETENCION = "RETENCION", "Aplicación de política de retención"


class RegistroAuditoria(ModeloSoloAnexado):
    """
    Bitácora de acciones sensibles (entidad AUDITORIA).

    Solo admite inserción: el modelo rechaza la edición y el borrado y, en
    PostgreSQL, un trigger lo impide también a nivel de base de datos.
    """

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        help_text="Actor de la acción. Nulo para acciones del sistema o de un anónimo.",
    )
    actor_descripcion = models.CharField(
        max_length=80,
        blank=True,
        help_text="Identificación del actor cuando no es un usuario: equipo de captura o nombre intentado.",
    )
    fecha_hora = models.DateTimeField(auto_now_add=True, db_index=True)
    accion = models.CharField(max_length=40, choices=Accion.choices)
    entidad = models.CharField(max_length=40)
    id_entidad = models.CharField(max_length=40, blank=True)
    valor_anterior = models.JSONField(null=True, blank=True)
    valor_nuevo = models.JSONField(null=True, blank=True)
    origen_ip = models.GenericIPAddressField(null=True, blank=True)
    detalle = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = "auditoria"
        verbose_name = "registro de auditoría"
        verbose_name_plural = "registros de auditoría"
        ordering = ["-fecha_hora", "-id"]
        indexes = [
            models.Index(fields=["entidad", "fecha_hora"], name="auditoria_entidad_fecha_idx"),
            models.Index(fields=["usuario", "fecha_hora"], name="auditoria_usuario_fecha_idx"),
            models.Index(fields=["accion"], name="auditoria_accion_idx"),
        ]

    def __str__(self):
        return f"{self.fecha_hora:%Y-%m-%d %H:%M} {self.accion} {self.entidad}"
