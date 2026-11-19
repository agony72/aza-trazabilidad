from django.urls import path

from apps.calidad import vistas

urlpatterns = [
    path("expedientes/<str:codigo>/", vistas.ExpedienteVista.as_view(), name="expediente"),
    path("expedientes/<str:codigo>/exportar/", vistas.ExportarExpedienteVista.as_view(), name="expediente-exportar"),
    path("expedientes/<str:codigo>/impresion/", vistas.RegistrarImpresionVista.as_view(), name="expediente-impresion"),
    path(
        "inspecciones/<int:pk>/observaciones/",
        vistas.ObservacionesInspeccionVista.as_view(),
        name="inspeccion-observaciones",
    ),
]
