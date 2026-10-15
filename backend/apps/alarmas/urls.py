from rest_framework.routers import SimpleRouter

from apps.alarmas.vistas import EventoViewSet, ReglaAlarmaViewSet

router = SimpleRouter(trailing_slash=True)
router.register("alarmas/reglas", ReglaAlarmaViewSet, basename="regla-alarma")
router.register("alarmas/eventos", EventoViewSet, basename="evento")

urlpatterns = router.urls
