from django.urls import path
from rest_framework.routers import SimpleRouter

from apps.inspecciones import vistas_ingesta
from apps.inspecciones.vistas import InspeccionViewSet

router = SimpleRouter(trailing_slash=True)
router.register("inspecciones", InspeccionViewSet, basename="inspeccion")

urlpatterns = [
    *router.urls,
    path("ingesta/inspecciones/", vistas_ingesta.RegistrarInspeccionVista.as_view(), name="ingesta-inspeccion"),
    path(
        "ingesta/inspecciones/<int:pk>/evidencia/",
        vistas_ingesta.EvidenciaInspeccionVista.as_view(),
        name="ingesta-evidencia",
    ),
    path("ingesta/estado/", vistas_ingesta.EstadoAgenteVista.as_view(), name="ingesta-estado"),
    path("ingesta/lote-en-curso/", vistas_ingesta.LoteEnCursoVista.as_view(), name="ingesta-lote-en-curso"),
    path(
        "ingesta/lotes/<str:codigo>/receta-vigente/",
        vistas_ingesta.RecetaVigenteVista.as_view(),
        name="ingesta-receta-vigente",
    ),
]
