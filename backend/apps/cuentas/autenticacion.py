"""Autenticación por sesión de Django y verificación del token CSRF."""

from django.middleware.csrf import CsrfViewMiddleware
from rest_framework import exceptions
from rest_framework.authentication import SessionAuthentication


class SesionAutenticacion(SessionAuthentication):
    """
    Sesión de Django en una cookie HttpOnly, con verificación CSRF.

    La usamos en vez de un JWT porque JavaScript no puede leer la cookie, y al cerrar
    sesión queda invalidada de inmediato en el servidor. Sin sesión se responde 401 (y no
    403) para que el frontend distinga «no ha iniciado sesión» de «no tiene permiso».
    """

    def authenticate_header(self, request):
        return 'Session realm="aza"'


class _VerificadorCsrf(CsrfViewMiddleware):
    def _reject(self, request, reason):
        return reason


def exigir_csrf(request) -> None:
    """
    Verificación CSRF para vistas anónimas que cambian estado (inicio de sesión).

    DRF solo verifica CSRF cuando ya existe una sesión; sin esta comprobación,
    un sitio externo podría iniciar sesión en el navegador de la víctima con
    una cuenta del atacante (login CSRF).
    """
    peticion = getattr(request, "_request", request)
    verificador = _VerificadorCsrf(lambda req: None)
    verificador.process_request(peticion)
    motivo = verificador.process_view(peticion, None, (), {})
    if motivo:
        raise exceptions.PermissionDenied("Solicitud rechazada: falta el token de seguridad (CSRF).")
