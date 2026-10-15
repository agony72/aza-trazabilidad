"""Registros estructurados en JSON."""

import json
import logging
from contextvars import ContextVar
from datetime import UTC, datetime

id_solicitud_actual: ContextVar[str] = ContextVar("id_solicitud_actual", default="-")

_CAMPOS_ESTANDAR = set(vars(logging.makeLogRecord({}))) | {"message", "asctime"}


class FiltroIdSolicitud(logging.Filter):
    def filter(self, record):
        record.id_solicitud = id_solicitud_actual.get()
        return True


class FormateadorJson(logging.Formatter):
    def format(self, record):
        datos = {
            "momento": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "nivel": record.levelname,
            "origen": record.name,
            "mensaje": record.getMessage(),
            "id_solicitud": getattr(record, "id_solicitud", "-"),
        }
        extras = {
            clave: valor
            for clave, valor in vars(record).items()
            if clave not in _CAMPOS_ESTANDAR and clave != "id_solicitud" and not clave.startswith("_")
        }
        if extras:
            datos["contexto"] = extras
        if record.exc_info:
            datos["excepcion"] = self.formatException(record.exc_info)
        return json.dumps(datos, ensure_ascii=False, default=str)
