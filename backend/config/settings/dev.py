"""Entorno de desarrollo local."""

import os

import config.settings.entorno  # noqa: F401  (carga backend/.env antes de los valores por defecto)

os.environ.setdefault("DJANGO_SECRET_KEY", "solo-desarrollo-no-usar-en-produccion")
os.environ.setdefault("DB_MOTOR", "sqlite")

from config.settings.base import *  # noqa: E402,F403
from config.settings.base import REST_FRAMEWORK  # noqa: E402

DEBUG = True

# El frontend de Vite corre en otro puerto y reenvía /api al backend, así que
# para el navegador todo es el mismo origen. Se aceptan igual ambos orígenes.
CSRF_TRUSTED_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]

REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ],
}

API_DOCS_PUBLICA = True
