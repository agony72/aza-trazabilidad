"""
Formato único de los errores de la API:

    {"detalle": "<mensaje>", "codigo": "<código>", "errores": {campo: [...]}}

Un error inesperado nunca muestra detalles internos al usuario; queda en el registro.
"""

import logging

from django.core.exceptions import PermissionDenied
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler

from apps.core.inmutable import RegistroInmutableError

log = logging.getLogger("aza.api")


class ErrorNegocio(exceptions.APIException):
    """Violación de una regla de negocio, con el mensaje literal que verá la persona."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "regla_negocio"

    def __init__(self, mensaje: str, codigo: str | None = None, estado: int | None = None):
        super().__init__(detail=mensaje, code=codigo or self.default_code)
        if estado:
            self.status_code = estado


def _primer_mensaje(errores) -> str:
    if isinstance(errores, list) and errores:
        return _primer_mensaje(errores[0])
    if isinstance(errores, dict) and errores:
        return _primer_mensaje(next(iter(errores.values())))
    return str(errores)


def manejador_excepciones(exc, context):
    if isinstance(exc, Http404):
        exc = exceptions.NotFound("El recurso solicitado no existe.")
    elif isinstance(exc, PermissionDenied):
        exc = exceptions.PermissionDenied("No tiene permisos para realizar esta acción")
    elif isinstance(exc, RegistroInmutableError):
        exc = ErrorNegocio(str(exc), "registro_inmutable", status.HTTP_409_CONFLICT)

    respuesta = exception_handler(exc, context)
    if respuesta is None:
        log.exception("Error no controlado en la API")
        return Response(
            {"detalle": "Ocurrió un error interno. Intente nuevamente.", "codigo": "error_interno"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    if isinstance(exc, exceptions.ValidationError):
        datos = respuesta.data
        cuerpo = {"detalle": _primer_mensaje(datos), "codigo": "validacion"}
        if isinstance(datos, dict):
            cuerpo["errores"] = datos
        respuesta.data = cuerpo
    elif isinstance(exc, exceptions.NotAuthenticated):
        respuesta.data = {"detalle": "Debe iniciar sesión.", "codigo": "no_autenticado"}
    elif isinstance(exc, exceptions.Throttled):
        respuesta.data = {
            "detalle": "Demasiadas solicitudes. Espere un momento e intente nuevamente.",
            "codigo": "limite_tasa",
        }
    else:
        datos = respuesta.data
        detalle = datos.get("detail", datos) if isinstance(datos, dict) else datos
        codigo = getattr(detalle, "code", None) or getattr(exc, "default_code", "error")
        respuesta.data = {"detalle": str(detalle), "codigo": str(codigo)}
    return respuesta
