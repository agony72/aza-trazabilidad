from django.urls import path

from apps.monitoreo import vistas

urlpatterns = [
    path("monitoreo/vigente/", vistas.VigenteVista.as_view(), name="monitoreo-vigente"),
    path("monitoreo/equipos/", vistas.EstadoCapturaVista.as_view(), name="monitoreo-equipos"),
    path("indicadores/", vistas.IndicadoresVista.as_view(), name="indicadores"),
    path("catalogos/", vistas.CatalogosVista.as_view(), name="catalogos"),
]
