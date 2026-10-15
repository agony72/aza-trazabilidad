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

_CAMPOS_SECRETOS = {"password", "clave", "hash_clave", "clave_servicio", "token"}


def _limpiar(valores):
    if not isinstance(valores, dict):
        return valores
    return {k: ("[omitido]" if k in _CAMPOS_SECRETOS else v) for k, v in valores.items()}


def _usuario_de(request):
    if request is None:
        return None
    usuario = getattr(request, "user", None)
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
        usuario=usuario or _usuario_de(request),
        actor_descripcion=actor_descripcion[:80],
        accion=accion,
        entidad=entidad[:40],
        id_entidad=str(id_entidad)[:40],
        valor_anterior=_limpiar(antes),
        valor_nuevo=_limpiar(despues),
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
