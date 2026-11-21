from django.urls import path
from rest_framework.routers import SimpleRouter

from apps.produccion.vistas import CerrarLoteEnCursoVista, LoteEnCursoVista, LoteViewSet

router = SimpleRouter(trailing_slash=True)
router.register("lotes", LoteViewSet, basename="lote")

# Antes del router: si no, "en-curso" se leería como el identificador de un lote.
urlpatterns = [
    path("lotes/en-curso/", LoteEnCursoVista.as_view(), name="lote-en-curso"),
    path("lotes/en-curso/cerrar/", CerrarLoteEnCursoVista.as_view(), name="lote-en-curso-cerrar"),
    *router.urls,
]
