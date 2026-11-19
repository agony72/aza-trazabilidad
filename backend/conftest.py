"""Fixtures compartidas por todas las pruebas."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.captura import credenciales
from apps.captura.models import EquipoCaptura
from apps.core.roles import CodigoRol
from apps.cuentas.models import Rol, Usuario
from apps.produccion.models import Lote
from apps.recetas.models import Receta, VersionReceta

CLAVE_VALIDA = "Clave-Segura#2026"


def despues_del_cambio() -> str:
    """Marca temporal posterior a una versión de receta recién creada (y no futura)."""
    return (timezone.localtime() + timedelta(seconds=2)).replace(microsecond=0).isoformat()


@pytest.fixture(autouse=True)
def cache_limpio():
    """django-axes y los límites de tasa usan la caché: se limpia entre pruebas."""
    from django.core.cache import cache

    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def crear_usuario(db):
    def crear(username="usuario.prueba", rol=CodigoRol.OPERADOR, password=CLAVE_VALIDA, **extra):
        return Usuario.objects.create_user(
            username=username, password=password, nombre=f"Nombre {username}", rol=Rol.objects.get(codigo=rol), **extra
        )

    return crear


@pytest.fixture
def usuarios(crear_usuario):
    return {
        CodigoRol.OPERADOR: crear_usuario("operador.prueba", CodigoRol.OPERADOR),
        CodigoRol.SUPERVISOR: crear_usuario("supervisor.prueba", CodigoRol.SUPERVISOR),
        CodigoRol.ADMINISTRADOR: crear_usuario("admin.prueba", CodigoRol.ADMINISTRADOR),
    }


@pytest.fixture
def cliente_de():
    """Cliente API con sesión iniciada para un usuario dado."""

    def cliente_para(usuario):
        cliente = APIClient()
        cliente.force_authenticate(usuario)
        return cliente

    return cliente_para


@pytest.fixture
def admin(usuarios):
    return usuarios[CodigoRol.ADMINISTRADOR]


@pytest.fixture
def receta(admin):
    receta = Receta.objects.create(nombre="SAE 1008 · 5,5 mm")
    VersionReceta.objects.create(
        receta=receta,
        numero_version=1,
        limite_min=Decimal("170"),
        limite_max=Decimal("190"),
        vigente_desde=timezone.now() - timedelta(days=30),
        autor=admin,
    )
    return receta


@pytest.fixture
def lote(receta):
    return Lote.objects.create(codigo="L-PRUEBA-001", receta=receta, fecha_inicio=timezone.now() - timedelta(days=5))


@pytest.fixture
def equipo_y_clave(db):
    equipo = EquipoCaptura.objects.create(nombre="Equipo de prueba")
    clave = credenciales.emitir_clave(equipo)
    return equipo, clave


@pytest.fixture
def cliente_planta(equipo_y_clave):
    equipo, clave = equipo_y_clave
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f"ClaveServicio {clave}")
    return cliente


@pytest.fixture
def payload(lote):
    """Resultado válido de inspección, en el formato que envía la planta."""

    contador = {"gatillo": 1000}

    def payload_con(**cambios):
        contador["gatillo"] += 1
        datos = {
            "numero_gatillo": contador["gatillo"],
            "fecha_hora": (timezone.localtime() - timedelta(minutes=5)).replace(microsecond=0).isoformat(),
            "codigo_lote": lote.codigo,
            "receta": lote.receta.nombre,
            "angulo_salida": "182.40",
            "confianza_angulo": "alta",
            "confianza_salida": "alta",
            "total_frames": 130,
            "frame_angulo": 57,
            "metricas": {"exit_angle_deg": 182.4, "angle_confidence": "alta"},
        }
        datos.update(cambios)
        return datos

    return payload_con


@pytest.fixture
def ingresar(cliente_planta, payload):
    """Registra un resultado por la API de ingesta y devuelve la respuesta."""

    def ingresar_con(**cambios):
        return cliente_planta.post("/api/v1/ingesta/inspecciones/", payload(**cambios), format="json")

    return ingresar_con
