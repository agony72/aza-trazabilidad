from rest_framework.routers import SimpleRouter

from apps.auditoria.vistas import RegistroAuditoriaViewSet

router = SimpleRouter(trailing_slash=True)
router.register("auditoria", RegistroAuditoriaViewSet, basename="auditoria")

urlpatterns = router.urls
