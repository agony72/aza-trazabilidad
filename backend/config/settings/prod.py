"""Entorno de producción: despliegue en contenedores detrás de Caddy (HTTPS)."""

from config.settings.base import *  # noqa: F403
from config.settings.entorno import env_int

DEBUG = False

# Todo el tráfico va cifrado. Caddy termina TLS y reenvía a Django.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = env_int("HSTS_SEGUNDOS", 31536000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = False
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_NAME = "__Host-aza_sesion"
CSRF_COOKIE_NAME = "__Host-aza_csrftoken"
