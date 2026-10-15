"""Paginación común para todas las listas de la API."""

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class PaginacionEstandar(PageNumberPagination):
    """Paginación que informa el total de coincidencias."""

    page_size = 25
    page_size_query_param = "tamano"
    max_page_size = 200
    page_query_param = "pagina"

    def get_paginated_response(self, data):
        return Response(
            {
                "total": self.page.paginator.count,
                "pagina": self.page.number,
                "paginas": self.page.paginator.num_pages,
                "tamano": self.get_page_size(self.request),
                "resultados": data,
            }
        )

    def get_paginated_response_schema(self, schema):
        return {
            "type": "object",
            "required": ["total", "pagina", "paginas", "tamano", "resultados"],
            "properties": {
                "total": {"type": "integer"},
                "pagina": {"type": "integer"},
                "paginas": {"type": "integer"},
                "tamano": {"type": "integer"},
                "resultados": schema,
            },
        }
