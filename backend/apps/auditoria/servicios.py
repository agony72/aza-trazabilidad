"""
Punto único de escritura de la bitácora de auditoría.

Ningún otro módulo crea `RegistroAuditoria` directamente: todos llaman a
`registrar()`. Así la forma de cada entrada (actor, IP, valores anterior y
nuevo) es uniforme y nunca se registran secretos.
"""

import logging

from apps.auditoria.models import Accion, RegistroAuditoria
from apps.core.red import ip_cliente

log = logging.getLogger("aza.auditoria")

CAMPOS_SECRETOS = {"password", "clave", "hash_clave", "clave_servicio", "token"}


def limpiar(valores):
    if not isinstance(valores, dict):
        return valores
    # Las claves nunca llegan a la bitácora, ni siquiera cifradas.
    return {k: ("[omitido]" if k in CAMPOS_SECRETOS else v) for k, v in valores.items()}


def usuario_de(request):
    if request is None:
        return None
    usuario = getattr(request, "user", None)
    # Un equipo de captura también autentica, pero no es un usuario: en ese caso queda sin usuario.
    return usuario if getattr(usuario, "is_authenticated", False) and hasattr(usuario, "rol_id") else None


def registrar(
    accion: str,
    entidad: str,
    id_entidad="",
    *,
    request=None,
    usuario=None,
    actor_descripcion: str = "",
    antes=None,
    despues=None,
    detalle: str = "",
) -> RegistroAuditoria:
    entrada = RegistroAuditoria.objects.create(
        usuario=usuario or usuario_de(request),
        # Los textos se recortan al largo de cada columna para que un detalle largo no haga fallar el registro.
        actor_descripcion=actor_descripcion[:80],
        accion=accion,
        entidad=entidad[:40],
        id_entidad=str(id_entidad)[:40],
        valor_anterior=limpiar(antes),
        valor_nuevo=limpiar(despues),
        origen_ip=ip_cliente(request) if request is not None else None,
        detalle=detalle[:200],
    )
    log.info("auditoria", extra={"accion": accion, "entidad": entidad, "id_entidad": str(id_entidad)})
    return entrada


def registrar_acceso_denegado(request, capacidad: str):
    registrar(
        Accion.ACCESO_DENEGADO,
        "permiso",
        capacidad,
        request=request,
        detalle=f"{request.method} {request.path}"[:200],
    )


def registrar_cierre_por_inactividad(request, motivo: str = "inactividad"):
    """Cierre automático de la sesión, por inactividad o por cumplir su duración máxima."""
    registrar(Accion.CIERRE_INACTIVIDAD, "sesion", request.user.pk, request=request, detalle=motivo)
