"""API de inicio y cierre de sesión, y administración de usuarios."""

import time

from django.contrib.auth import authenticate, login, logout
from django.db.models import Q
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.permisos import Capacidad, TieneCapacidad
from apps.cuentas import servicios
from apps.cuentas.autenticacion import exigir_csrf
from apps.cuentas.bloqueo import MENSAJE_BLOQUEO
from apps.cuentas.middleware import CLAVE_INICIO_SESION
from apps.cuentas.models import Rol, Usuario
from apps.cuentas.serializers import (
    EstablecerClaveSerializer,
    InicioSesionSerializer,
    RolSerializer,
    SesionSerializer,
    UsuarioActualizarSerializer,
    UsuarioCrearSerializer,
    UsuarioSerializer,
)

MSG_CREDENCIALES = "Usuario o clave incorrectos"


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfVista(APIView):
    """Entrega el token CSRF que el frontend debe reenviar en la cabecera X-CSRFToken."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(summary="Token CSRF para las escrituras", responses=OpenApiTypes.OBJECT)
    def get(self, request, version=None):
        return Response({"csrf": get_token(request)})


class InicioSesionVista(APIView):
    """
    El mensaje ante un fallo es siempre el mismo, exista o no el
    usuario, para no revelar qué cuentas existen.
    """

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "inicio_sesion"

    @extend_schema(summary="Iniciar sesión", request=InicioSesionSerializer, responses=SesionSerializer)
    def post(self, request, version=None):
        exigir_csrf(request)
        datos = InicioSesionSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        peticion = request._request
        usuario = authenticate(
            peticion, username=datos.validated_data["username"], password=datos.validated_data["password"]
        )
        if getattr(peticion, "axes_locked_out", False):
            return Response(
                {"detalle": MENSAJE_BLOQUEO, "codigo": "cuenta_bloqueada"}, status=status.HTTP_429_TOO_MANY_REQUESTS
            )
        if usuario is None:
            return Response({"detalle": MSG_CREDENCIALES, "codigo": "credenciales"}, status=status.HTTP_400_BAD_REQUEST)
        # login() rota el identificador de sesión (fijación de sesión) y el token CSRF.
        login(peticion, usuario)
        peticion.session[CLAVE_INICIO_SESION] = int(time.time())
        cuerpo = SesionSerializer(usuario).data
        cuerpo["csrf"] = get_token(peticion)
        return Response(cuerpo)


class CierreSesionVista(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Cerrar sesión", request=None, responses={204: None})
    def post(self, request, version=None):
        logout(request._request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SesionVista(APIView):
    """Datos del usuario en sesión y sus capacidades, para armar el menú por perfil."""

    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Usuario en sesión y sus capacidades", responses=SesionSerializer)
    def get(self, request, version=None):
        return Response(SesionSerializer(request.user).data)


class RolVista(APIView):
    permission_classes = [TieneCapacidad]
    capacidad = Capacidad.ADMINISTRAR_USUARIOS

    @extend_schema(summary="Perfiles disponibles", responses=RolSerializer(many=True))
    def get(self, request, version=None):
        return Response(RolSerializer(Rol.objects.all(), many=True).data)


class UsuarioViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet
):
    """No existe operación de borrado: se desactiva."""

    permission_classes = [TieneCapacidad]
    capacidad = Capacidad.ADMINISTRAR_USUARIOS
    serializer_class = UsuarioSerializer

    def get_queryset(self):
        consulta = Usuario.objects.select_related("rol").order_by("username")
        params = self.request.query_params
        if texto := params.get("buscar", "").strip()[:50]:
            consulta = consulta.filter(Q(username__icontains=texto) | Q(nombre__icontains=texto))
        if rol := params.get("rol"):
            consulta = consulta.filter(rol__codigo=rol)
        if (activo := params.get("activo")) in {"true", "false"}:
            consulta = consulta.filter(is_active=activo == "true")
        return consulta

    def create(self, request, *args, **kwargs):
        entrada = UsuarioCrearSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data
        usuario = servicios.crear_usuario(
            username=datos["username"],
            nombre=datos["nombre"],
            rol=datos["rol"],
            password=datos["password"],
            autor=request.user,
            request=request,
        )
        return Response(UsuarioSerializer(usuario).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        usuario = self.get_object()
        entrada = UsuarioActualizarSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        servicios.actualizar_usuario(usuario=usuario, autor=request.user, request=request, **entrada.validated_data)
        return Response(UsuarioSerializer(usuario).data)

    @action(detail=True, methods=["post"])
    def desactivar(self, request, pk=None, version=None):
        usuario = servicios.cambiar_estado(usuario=self.get_object(), activo=False, autor=request.user, request=request)
        return Response(UsuarioSerializer(usuario).data)

    @action(detail=True, methods=["post"])
    def reactivar(self, request, pk=None, version=None):
        usuario = servicios.cambiar_estado(usuario=self.get_object(), activo=True, autor=request.user, request=request)
        return Response(UsuarioSerializer(usuario).data)

    @action(detail=True, methods=["post"], url_path="establecer-clave")
    def establecer_clave(self, request, pk=None, version=None):
        usuario = self.get_object()
        entrada = EstablecerClaveSerializer(data=request.data, context={"usuario": usuario})
        entrada.is_valid(raise_exception=True)
        servicios.establecer_clave(
            usuario=usuario, password=entrada.validated_data["password"], autor=request.user, request=request
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
