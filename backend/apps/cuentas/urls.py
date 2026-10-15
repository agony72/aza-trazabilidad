from django.urls import path
from rest_framework.routers import SimpleRouter

from apps.cuentas import vistas

router = SimpleRouter(trailing_slash=True)
router.register("usuarios", vistas.UsuarioViewSet, basename="usuario")

urlpatterns = [
    path("auth/csrf/", vistas.CsrfVista.as_view(), name="auth-csrf"),
    path("auth/inicio-sesion/", vistas.InicioSesionVista.as_view(), name="auth-inicio-sesion"),
    path("auth/cierre-sesion/", vistas.CierreSesionVista.as_view(), name="auth-cierre-sesion"),
    path("auth/sesion/", vistas.SesionVista.as_view(), name="auth-sesion"),
    path("roles/", vistas.RolVista.as_view(), name="roles"),
    *router.urls,
]
