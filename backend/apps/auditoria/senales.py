"""Registro automático en la bitácora de los eventos de sesión y de los accesos sin permiso."""

from axes.signals import user_locked_out
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from apps.auditoria.models import Accion
from apps.auditoria.servicios import registrar, registrar_acceso_denegado
from apps.core.senales import acceso_denegado


@receiver(user_logged_in, dispatch_uid="auditoria_inicio_sesion")
def inicio_sesion(sender, request, user, **kwargs):
    registrar(Accion.INICIO_SESION, "sesion", user.pk, request=request, usuario=user)


@receiver(user_logged_out, dispatch_uid="auditoria_cierre_sesion")
def cierre_sesion(sender, request, user, **kwargs):
    if user is not None:
        registrar(Accion.CIERRE_SESION, "sesion", user.pk, request=request, usuario=user)


@receiver(user_login_failed, dispatch_uid="auditoria_intento_fallido")
def intento_fallido(sender, credentials, request=None, **kwargs):
    # Solo el nombre intentado: nunca la clave.
    nombre = str(credentials.get("username", ""))[:50]
    registrar(Accion.INTENTO_FALLIDO, "sesion", request=request, actor_descripcion=nombre)


@receiver(user_locked_out, dispatch_uid="auditoria_bloqueo")
def bloqueo(sender, request, username=None, ip_address=None, **kwargs):
    registrar(
        Accion.BLOQUEO_CUENTA,
        "usuario",
        request=request,
        actor_descripcion=str(username or "")[:50],
        detalle="Bloqueo de 15 minutos por intentos fallidos consecutivos",
    )


@receiver(acceso_denegado, dispatch_uid="auditoria_acceso_denegado")
def acceso_sin_permiso(sender, request, capacidad, **kwargs):
    registrar_acceso_denegado(request, capacidad)
