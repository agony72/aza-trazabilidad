"""Autenticación del equipo de planta con su clave de servicio."""

from django.utils import timezone
from rest_framework import exceptions
from rest_framework.authentication import BaseAuthentication
from rest_framework.permissions import BasePermission

from apps.auditoria.models import Accion
from apps.auditoria.servicios import registrar
from apps.captura import credenciales
from apps.captura.models import EquipoCaptura, PrincipalServicio

ESQUEMA = "ClaveServicio"
MSG_CREDENCIAL_INVALIDA = "Credencial de servicio no válida"


class CredencialServicioAutenticacion(BaseAuthentication):
    """
    Autenticación del sistema de captura: `Authorization: ClaveServicio <clave>`.

    Una solicitud sin la cabecera o con una clave inválida se rechaza con 401 y
    el rechazo queda en la bitácora (suplantación del sistema de captura).
    """

    def authenticate(self, request):
        cabecera = request.headers.get("Authorization", "")
        esquema, espacio, clave = cabecera.partition(" ")
        # La cabecera esperada es "ClaveServicio <clave>"; cualquier otra cosa se rechaza y queda registrada.
        if esquema != ESQUEMA or not clave.strip():
            self.rechazar(request, "sin credencial")
        equipo = credenciales.verificar(clave.strip())
        if equipo is None:
            self.rechazar(request, "credencial inválida o revocada")
        # Con esto el panel sabe si la planta sigue conectada aunque no esté enviando resultados.
        EquipoCaptura.objects.filter(pk=equipo.pk).update(ultimo_contacto=timezone.now())
        return PrincipalServicio(equipo), None

    def authenticate_header(self, request):
        return ESQUEMA

    @staticmethod
    def rechazar(request, motivo):
        registrar(
            Accion.CREDENCIAL_RECHAZADA,
            "ingesta",
            request=request._request if hasattr(request, "_request") else request,
            actor_descripcion="sistema de captura",
            detalle=motivo,
        )
        raise exceptions.AuthenticationFailed(MSG_CREDENCIAL_INVALIDA)


class EsSistemaCaptura(BasePermission):
    message = MSG_CREDENCIAL_INVALIDA

    def has_permission(self, request, view):
        return isinstance(request.user, PrincipalServicio)
