"""Registro automático de los eventos de sesión en la bitácora."""

from axes.signals import user_locked_out
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from apps.auditoria.models import Accion
from apps.auditoria.servicios import registrar


@receiver(user_logged_in, dispatch_uid="auditoria_inicio_sesion")
def _inicio_sesion(sender, request, user, **kwargs):
    registrar(Accion.INICIO_SESION, "sesion", user.pk, request=request, usuario=user)


@receiver(user_logged_out, dispatch_uid="auditoria_cierre_sesion")
def _cierre_sesion(sender, request, user, **kwargs):
    if user is not None:
        registrar(Accion.CIERRE_SESION, "sesion", user.pk, request=request, usuario=user)


@receiver(user_login_failed, dispatch_uid="auditoria_intento_fallido")
def _intento_fallido(sender, credentials, request=None, **kwargs):
    # Solo el nombre intentado: nunca la clave.
    nombre = str(credentials.get("username", ""))[:50]
    registrar(Accion.INTENTO_FALLIDO, "sesion", request=request, actor_descripcion=nombre)


@receiver(user_locked_out, dispatch_uid="auditoria_bloqueo")
def _bloqueo(sender, request, username=None, ip_address=None, **kwargs):
    registrar(
        Accion.BLOQUEO_CUENTA,
        "usuario",
        request=request,
        actor_descripcion=str(username or "")[:50],
        detalle="Bloqueo de 15 minutos por intentos fallidos consecutivos",
    )
