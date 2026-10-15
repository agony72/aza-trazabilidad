from rest_framework.routers import SimpleRouter

from apps.captura.vistas import EquipoViewSet

router = SimpleRouter(trailing_slash=True)
router.register("equipos", EquipoViewSet, basename="equipo")

urlpatterns = router.urls
