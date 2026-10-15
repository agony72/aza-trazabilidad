"""Cierre automático de la sesión por inactividad o por duración máxima."""

import time

from django.conf import settings
from django.contrib.auth import logout

CLAVE_ULTIMA_ACTIVIDAD = "aza_ultima_actividad"
CLAVE_INICIO_SESION = "aza_inicio_sesion"
# El frontend marca así las consultas que hace solo, sin que la persona haga nada
# (el indicador de captura, los paneles que se refrescan). No cuentan como actividad.
CABECERA_AUTOMATICA = "X-Consulta-Automatica"


class InactividadSesionMiddleware:
    """
    Cierra la sesión tras 30 minutos sin uso o al cumplir 8 horas (un turno).

    El tope de 8 horas se controla aquí porque Django renueva el vencimiento de la cookie
    cada vez que la sesión cambia. Las consultas automáticas no cuentan como uso.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            ahora = int(time.time())
            sesion = request.session
            inicio = sesion.setdefault(CLAVE_INICIO_SESION, ahora)
            ultima = sesion.get(CLAVE_ULTIMA_ACTIVIDAD, ahora)
            if ahora - inicio > settings.SESSION_COOKIE_AGE:
                self._cerrar(request, "duración máxima")
            elif ahora - ultima > settings.SESSION_INACTIVIDAD_SEGUNDOS:
                self._cerrar(request, "inactividad")
            elif request.headers.get(CABECERA_AUTOMATICA) != "1":
                sesion[CLAVE_ULTIMA_ACTIVIDAD] = ahora
        return self.get_response(request)

    @staticmethod
    def _cerrar(request, motivo):
        from apps.auditoria.servicios import registrar_cierre_por_inactividad

        registrar_cierre_por_inactividad(request, motivo)
        logout(request)
