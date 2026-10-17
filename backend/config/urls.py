from csp.decorators import csp_update
from django.conf import settings
from django.contrib import admin
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from django.urls import include, path, re_path
from django.views.decorators.http import require_GET
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerSplitView

# Todas las rutas de la API llevan la versión en la ruta.
API = [
    path("", include("apps.cuentas.urls")),
    path("", include("apps.recetas.urls")),
    path("", include("apps.produccion.urls")),
    path("", include("apps.inspecciones.urls")),
    path("", include("apps.calidad.urls")),
    path("", include("apps.monitoreo.urls")),
    path("", include("apps.alarmas.urls")),
    path("", include("apps.auditoria.urls")),
    path("", include("apps.captura.urls")),
]


@require_GET
def salud(request):
    """Sonda de disponibilidad para el orquestador de contenedores. Sin datos internos."""
    return JsonResponse({"estado": "ok"})


esquema = SpectacularAPIView.as_view()
# Swagger UI en su versión "split": su script se sirve como archivo aparte y cumple la
# política de contenido. Solo la hoja de estilos base de la página va en línea.
documentacion = csp_update({"style-src": ["'unsafe-inline'"]})(SpectacularSwaggerSplitView.as_view(url_name="esquema"))
if not settings.API_DOCS_PUBLICA:
    esquema = staff_member_required(esquema)
    documentacion = staff_member_required(documentacion)

admin.site.site_header = "AZA Trazabilidad — administración técnica"
admin.site.site_title = "AZA Trazabilidad"

urlpatterns = [
    re_path(r"^api/(?P<version>v1)/", include(API)),
    path("api/salud/", salud, name="salud"),
    path("api/esquema/", esquema, name="esquema"),
    path("api/docs/", documentacion, name="documentacion"),
    path("gestion-tecnica/", admin.site.urls),
]
