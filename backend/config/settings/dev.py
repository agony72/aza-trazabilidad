"""Entorno de desarrollo local."""

import os

import config.settings.entorno  # noqa: F401  (carga backend/.env antes de los valores por defecto)

os.environ.setdefault("DJANGO_SECRET_KEY", "solo-desarrollo-no-usar-en-produccion")
os.environ.setdefault("DB_MOTOR", "sqlite")

from config.settings.base import *  # noqa: E402,F403
from config.settings.base import DATABASES, REST_FRAMEWORK  # noqa: E402
from config.settings.entorno import env_int  # noqa: E402

DEBUG = True

# runserver atiende cada solicitud en un hilo nuevo. Con conexiones persistentes cada hilo deja
# la suya abierta 60 s, y en la prueba de estrés PostgreSQL se quedó sin conexiones con 80 usuarios.
# En producción Gunicorn usa un número fijo de procesos y ahí sí conviene reutilizarlas.
DATABASES["default"]["CONN_MAX_AGE"] = env_int("DB_CONN_MAX_AGE", 0)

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
