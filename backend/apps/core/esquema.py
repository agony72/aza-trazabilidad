"""
Descripción de los dos mecanismos de autenticación para la documentación de la API.

Sin esto, la documentación interactiva no sabría cómo se autentica cada ruta: la
sesión de una persona viaja en una cookie y el sistema de captura usa su clave de
servicio en la cabecera Authorization.
"""

from django.conf import settings
from drf_spectacular.extensions import OpenApiAuthenticationExtension


class SesionEsquema(OpenApiAuthenticationExtension):
    target_class = "apps.cuentas.autenticacion.SesionAutenticacion"
    name = "sesion"

    def get_security_definition(self, auto_schema):
        return {
            "type": "apiKey",
            "in": "cookie",
            "name": settings.SESSION_COOKIE_NAME,
            "description": "Sesión iniciada en /auth/inicio-sesion/. Las escrituras exigen la cabecera X-CSRFToken.",
        }


class ClaveServicioEsquema(OpenApiAuthenticationExtension):
    target_class = "apps.captura.autenticacion.CredencialServicioAutenticacion"
    name = "claveServicio"

    def get_security_definition(self, auto_schema):
        return {
            "type": "apiKey",
            "in": "header",
            "name": "Authorization",
            "description": "Formato: «ClaveServicio <clave>». Se emite en Configuración > Equipos de captura.",
        }
