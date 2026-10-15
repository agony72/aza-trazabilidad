from rest_framework.routers import SimpleRouter

from apps.produccion.vistas import LoteViewSet

router = SimpleRouter(trailing_slash=True)
router.register("lotes", LoteViewSet, basename="lote")

urlpatterns = router.urls
