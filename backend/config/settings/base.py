"""
Configuración común a todos los entornos.

Los valores sensibles o dependientes del entorno se leen de variables de
entorno. Ningún secreto vive en el repositorio: ver `.env.example`.
"""

from datetime import timedelta
from pathlib import Path

from csp.constants import NONE, SELF

from config.settings.entorno import env, env_bool, env_int, env_list

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = False
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

# ---------------------------------------------------------------------------
# Aplicaciones
# ---------------------------------------------------------------------------
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

TERCEROS_APPS = [
    "rest_framework",
    "drf_spectacular",
    "drf_spectacular_sidecar",
    "axes",
    "csp",
]

# Un módulo por tema del negocio (vista de desarrollo del modelo 4+1).
PROYECTO_APPS = [
    "apps.core",
    "apps.auditoria",
    "apps.cuentas",
    "apps.recetas",
    "apps.produccion",
    "apps.captura",
    "apps.inspecciones",
    "apps.calidad",
    "apps.alarmas",
    "apps.monitoreo",
]

INSTALLED_APPS = DJANGO_APPS + TERCEROS_APPS + PROYECTO_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.core.middleware.IdentificadorSolicitudMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.cuentas.middleware.InactividadSesionMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "csp.middleware.CSPMiddleware",
    # Debe ir al final: intercepta los bloqueos por intentos fallidos.
    "axes.middleware.AxesMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# ---------------------------------------------------------------------------
# Base de datos
# PostgreSQL es el motor de referencia. SQLite queda solo para desarrollo
# rápido sin servicios externos; las reglas propias de PostgreSQL (triggers de
# inmutabilidad, índice GIN sobre las métricas) se instalan solo en PostgreSQL.
# ---------------------------------------------------------------------------
DB_MOTOR = env("DB_MOTOR", "postgresql")

if DB_MOTOR == "postgresql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("DB_NOMBRE", "aza_trazabilidad"),
            "USER": env("DB_USUARIO", "aza_app"),
            "PASSWORD": env("DB_CLAVE"),
            "HOST": env("DB_HOST", "localhost"),
            "PORT": env("DB_PUERTO", "5432"),
            "CONN_MAX_AGE": env_int("DB_CONN_MAX_AGE", 60),
            "CONN_HEALTH_CHECKS": True,
            # Si PostgreSQL no responde, falla a los 5 s con un error claro en vez de quedarse esperando.
            "OPTIONS": {"sslmode": env("DB_SSLMODE", "prefer"), "connect_timeout": env_int("DB_TIEMPO_ESPERA", 5)},
        }
    }
elif DB_MOTOR == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / env("DB_NOMBRE", "aza_dev.sqlite3"),
        }
    }
else:
    raise ValueError(f"DB_MOTOR no soportado: {DB_MOTOR!r}. Use 'postgresql' o 'sqlite'.")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Autenticación
# ---------------------------------------------------------------------------
AUTH_USER_MODEL = "cuentas.Usuario"

# Argon2id primero: es el algoritmo recomendado por OWASP para claves.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "apps.cuentas.validadores.PoliticaClaveValidator"},
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

# Bloqueo por fuerza bruta: 5 intentos fallidos -> 15 minutos.
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(minutes=15)
AXES_LOCKOUT_PARAMETERS = ["username"]
AXES_RESET_ON_SUCCESS = True
AXES_LOCKOUT_CALLABLE = "apps.cuentas.bloqueo.respuesta_bloqueo"
AXES_USERNAME_FORM_FIELD = "username"
AXES_VERBOSE = False
# El bloqueo es por cuenta y no por IP a propósito: en planta varios operadores
# salen a internet por la misma dirección, y bloquear la IP dejaría fuera a
# toda la línea por los errores de una sola persona. El abuso desde una IP se
# contiene con el límite de tasa del inicio de sesión (THROTTLE_INICIO_SESION).
SILENCED_SYSTEM_CHECKS = ["axes.W006"]

# Sesión de un turno como máximo, con cierre por inactividad.
SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_NAME = "aza_sesion"
SESSION_INACTIVIDAD_SEGUNDOS = env_int("SESION_INACTIVIDAD_MINUTOS", 30) * 60

# El frontend obtiene el token CSRF desde /api/v1/auth/csrf/ y lo reenvía en
# la cabecera X-CSRFToken; ningún script necesita leer la cookie.
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_NAME = "aza_csrftoken"
CSRF_HEADER_NAME = "HTTP_X_CSRFTOKEN"
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "")

# ---------------------------------------------------------------------------
# Cabeceras de seguridad (OWASP A05)
# ---------------------------------------------------------------------------
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"

CONTENT_SECURITY_POLICY = {
    "DIRECTIVES": {
        "default-src": [SELF],
        "script-src": [SELF],
        "style-src": [SELF],
        "img-src": [SELF, "data:", "blob:"],
        "font-src": [SELF],
        "connect-src": [SELF],
        "object-src": [NONE],
        "base-uri": [SELF],
        "frame-ancestors": [NONE],
        "form-action": [SELF],
    },
}

# ---------------------------------------------------------------------------
# Django REST Framework
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.cuentas.autenticacion.SesionAutenticacion",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_PAGINATION_CLASS": "apps.core.paginacion.PaginacionEstandar",
    "PAGE_SIZE": 25,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.AnonRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "user": env("THROTTLE_USUARIO", "600/min"),
        "anon": env("THROTTLE_ANONIMO", "60/min"),
        "inicio_sesion": env("THROTTLE_INICIO_SESION", "10/min"),
        "ingesta": env("THROTTLE_INGESTA", "600/min"),
        "exportacion": env("THROTTLE_EXPORTACION", "20/hour"),
    },
    # Mismo criterio que la bitácora para identificar el origen de una solicitud:
    # detrás de Caddy se confía solo en la última IP que agregó el proxy.
    "NUM_PROXIES": env_int("PROXIES_CONFIABLES", 0),
    "EXCEPTION_HANDLER": "apps.core.excepciones.manejador_excepciones",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_VERSIONING_CLASS": "rest_framework.versioning.URLPathVersioning",
    "DEFAULT_VERSION": "v1",
    "ALLOWED_VERSIONS": ["v1"],
    "DATETIME_FORMAT": "iso-8601",
    "COERCE_DECIMAL_TO_STRING": False,
    "UNAUTHENTICATED_USER": "django.contrib.auth.models.AnonymousUser",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "AZA Trazabilidad — API",
    "DESCRIPTION": (
        "Interfaz de programación del Sistema Web de Monitoreo y Trazabilidad. "
        "Las rutas /ingesta/ son de uso exclusivo del sistema de captura y se "
        "autentican con credencial de servicio."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    "REDOC_DIST": "SIDECAR",
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {"ConfianzaEnum": "apps.inspecciones.dominio.Confianza"},
}

# ---------------------------------------------------------------------------
# Internacionalización
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "es-cl"
TIME_ZONE = "America/Santiago"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# Archivos estáticos y evidencia visual
# La evidencia nunca se sirve como archivo público: se entrega a través de
# una vista autenticada (desarrollo) o de un enlace firmado de corta duración
# (almacenamiento S3/MinIO en producción).
# ---------------------------------------------------------------------------
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

ALMACEN_EVIDENCIA = env("ALMACEN_EVIDENCIA", "local")

if ALMACEN_EVIDENCIA == "s3":
    _almacen_evidencia = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": env("S3_BUCKET_EVIDENCIA", "aza-evidencia"),
            "endpoint_url": env("S3_ENDPOINT_URL", None),
            "access_key": env("S3_ACCESS_KEY"),
            "secret_key": env("S3_SECRET_KEY"),
            "region_name": env("S3_REGION", "us-east-1"),
            "default_acl": None,
            "querystring_auth": True,
            "querystring_expire": 300,
            "file_overwrite": False,
            "addressing_style": "path",
        },
    }
else:
    _almacen_evidencia = {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": BASE_DIR / "almacen_privado" / "evidencia"},
    }

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": BASE_DIR / "almacen_privado" / "general"},
    },
    "evidencia": _almacen_evidencia,
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# Tamaño máximo de una imagen diagnóstica recibida.
EVIDENCIA_TAMANO_MAXIMO_BYTES = env_int("EVIDENCIA_TAMANO_MAXIMO_BYTES", 5 * 1024 * 1024)
DATA_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024

# ---------------------------------------------------------------------------
# Parámetros del negocio
# Las cifras marcadas como supuesto deben confirmarse con la empresa.
# ---------------------------------------------------------------------------
AZA = {
    # Supuesto: tres turnos de 8 horas. Hora de inicio de cada turno.
    "TURNOS": [("A", "07:00"), ("B", "15:00"), ("C", "23:00")],
    # Últimos veinte batches en la vista del operador.
    "TENDENCIA_CANTIDAD": 20,
    # Bajo este número de registros un indicador no se informa.
    "MINIMO_REGISTROS_INDICADOR": env_int("MINIMO_REGISTROS_INDICADOR", 5),
    # Período por defecto del histórico.
    "HISTORICO_DIAS_POR_DEFECTO": 7,
    # Holgura de reloj aceptada entre la planta y el servidor.
    "TOLERANCIA_RELOJ_SEGUNDOS": env_int("TOLERANCIA_RELOJ_SEGUNDOS", 60),
    # Retenciones independientes. Supuestos a validar con calidad.
    "RETENCION_EVIDENCIA_DIAS": env_int("RETENCION_EVIDENCIA_DIAS", 90),
    "RETENCION_IDENTIDAD_OPERADOR_DIAS": env_int("RETENCION_IDENTIDAD_OPERADOR_DIAS", 365),
    # Aviso cuando la cola local supera este porcentaje.
    "COLA_PORCENTAJE_ALERTA": 80,
    # Un equipo sin contacto durante este tiempo se marca como inactivo.
    "EQUIPO_MINUTOS_SIN_CONTACTO": env_int("EQUIPO_MINUTOS_SIN_CONTACTO", 10),
}

# Proxies de confianza delante de Django (Caddy). Se usa para obtener la IP
# real del cliente sin aceptar cabeceras X-Forwarded-For falsificadas.
PROXIES_CONFIABLES = env_int("PROXIES_CONFIABLES", 0)

# ---------------------------------------------------------------------------
# Registros estructurados: JSON, sin datos personales.
# ---------------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "id_solicitud": {"()": "apps.core.registro.FiltroIdSolicitud"},
    },
    "formatters": {
        "json": {"()": "apps.core.registro.FormateadorJson"},
    },
    "handlers": {
        "consola": {
            "class": "logging.StreamHandler",
            "formatter": "json",
            "filters": ["id_solicitud"],
        },
    },
    "root": {"handlers": ["consola"], "level": env("LOG_NIVEL", "INFO")},
    "loggers": {
        "django.request": {"level": "WARNING"},
        "axes": {"level": "WARNING"},
    },
}

# Documentación de la API visible solo para administradores autenticados.
API_DOCS_PUBLICA = env_bool("API_DOCS_PUBLICA", False)
