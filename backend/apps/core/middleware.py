"""Le asigna un identificador a cada solicitud para poder seguirla en los registros."""

import uuid

from apps.core.registro import id_solicitud_actual

CABECERA = "X-Request-ID"


class IdentificadorSolicitudMiddleware:
    """Asigna un identificador a cada solicitud para correlacionar los registros."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        entrante = request.headers.get(CABECERA, "")
        # El identificador entrante solo se acepta si tiene forma de UUID.
        try:
            identificador = str(uuid.UUID(entrante))
        except ValueError:
            identificador = str(uuid.uuid4())
        request.id_solicitud = identificador
        token = id_solicitud_actual.set(identificador)
        try:
            respuesta = self.get_response(request)
        finally:
            id_solicitud_actual.reset(token)
        respuesta[CABECERA] = identificador
        return respuesta
