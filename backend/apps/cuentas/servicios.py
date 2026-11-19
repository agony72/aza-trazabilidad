"""Administración de cuentas. Toda acción queda en la bitácora."""

from django.contrib.auth import update_session_auth_hash
from django.db import transaction

from apps.auditoria.models import Accion
from apps.auditoria.servicios import registrar
from apps.core.excepciones import ErrorNegocio
from apps.cuentas.models import Usuario


def datos(usuario: Usuario) -> dict:
    return {"username": usuario.username, "nombre": usuario.nombre, "rol": usuario.rol.codigo}


@transaction.atomic
def crear_usuario(*, username, nombre, rol, password, autor, request=None) -> Usuario:
    usuario = Usuario.objects.create_user(username=username, password=password, nombre=nombre.strip(), rol=rol)
    registrar(Accion.ALTA, "usuario", usuario.pk, request=request, usuario=autor, despues=datos(usuario))
    return usuario


@transaction.atomic
def actualizar_usuario(*, usuario: Usuario, autor, request=None, nombre=None, rol=None) -> Usuario:
    antes = datos(usuario)
    if rol is not None and rol.pk != usuario.rol_id:
        # Nadie puede subirse ni bajarse el rol a sí mismo.
        if usuario.pk == autor.pk:
            raise ErrorNegocio("No puede cambiar su propio rol", "cambio_rol_propio")
        usuario.rol = rol
    if nombre is not None:
        usuario.nombre = nombre.strip()
    usuario.save(update_fields=["nombre", "rol"])
    despues = datos(usuario)
    if antes != despues:
        accion = Accion.CAMBIO_ROL if antes["rol"] != despues["rol"] else Accion.MODIFICACION
        registrar(accion, "usuario", usuario.pk, request=request, usuario=autor, antes=antes, despues=despues)
    return usuario


@transaction.atomic
def cambiar_estado(*, usuario: Usuario, activo: bool, autor, request=None) -> Usuario:
    """Un usuario no se elimina: se desactiva y conserva su trazabilidad."""
    if usuario.pk == autor.pk and not activo:
        raise ErrorNegocio("No puede desactivar su propia cuenta", "desactivacion_propia")
    if usuario.is_active == activo:
        return usuario
    usuario.is_active = activo
    usuario.save(update_fields=["is_active"])
    registrar(
        Accion.REACTIVACION if activo else Accion.DESACTIVACION,
        "usuario",
        usuario.pk,
        request=request,
        usuario=autor,
        antes={"activo": not activo},
        despues={"activo": activo},
    )
    return usuario


@transaction.atomic
def establecer_clave(*, usuario: Usuario, password: str, autor, request=None) -> None:
    usuario.set_password(password)
    usuario.save(update_fields=["password", "clave_cambiada_en"])
    # Si la persona cambia su propia clave, su sesión actual sigue abierta; las demás se cierran.
    if request is not None and usuario.pk == autor.pk:
        update_session_auth_hash(request, usuario)
    registrar(Accion.CAMBIO_CLAVE, "usuario", usuario.pk, request=request, usuario=autor)
