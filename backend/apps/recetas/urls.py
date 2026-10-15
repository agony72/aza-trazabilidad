from rest_framework.routers import SimpleRouter

from apps.recetas.vistas import RecetaViewSet

router = SimpleRouter(trailing_slash=True)
router.register("recetas", RecetaViewSet, basename="receta")

urlpatterns = router.urls
