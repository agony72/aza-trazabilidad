"""Entorno de pruebas automatizadas."""

import os

import config.settings.entorno  # noqa: F401  (carga backend/.env antes de los valores por defecto)

os.environ.setdefault("DJANGO_SECRET_KEY", "solo-pruebas")
os.environ.setdefault("DB_MOTOR", "sqlite")

from config.settings.base import *  # noqa: E402,F403
from config.settings.base import BASE_DIR, REST_FRAMEWORK  # noqa: E402

# Hash rápido solo para acelerar las pruebas; producción usa Argon2.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

if os.environ.get("DB_MOTOR") == "sqlite":
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "evidencia": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# Sin límites de tasa en las pruebas, salvo en las que los verifican.
REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "DEFAULT_THROTTLE_CLASSES": [],
}

AXES_ENABLED = True
LOGGING = {"version": 1, "disable_existing_loggers": False}
STATIC_ROOT = BASE_DIR / "staticfiles"
