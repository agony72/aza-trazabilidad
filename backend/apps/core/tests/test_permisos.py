"""
Matriz de autorización: operador lo justo, supervisor ve todo, administrador configura.

Se recorre cada perfil contra cada ruta: lo permitido responde 2xx y lo
prohibido responde 403 con el mensaje literal y deja rastro en la bitácora.
"""

import pytest

from apps.auditoria.models import Accion, RegistroAuditoria
from apps.core.roles import CodigoRol

OP, SUP, ADM = CodigoRol.OPERADOR, CodigoRol.SUPERVISOR, CodigoRol.ADMINISTRADOR

RUTAS = [
    ("/api/v1/monitoreo/vigente/", {OP, SUP, ADM}),
    ("/api/v1/inspecciones/", {SUP, ADM}),
    ("/api/v1/expedientes/L-PRUEBA-001/", {SUP, ADM}),
    ("/api/v1/indicadores/", {SUP, ADM}),
    ("/api/v1/usuarios/", {ADM}),
    ("/api/v1/recetas/", {SUP, ADM}),
    ("/api/v1/lotes/", {SUP, ADM}),
    ("/api/v1/alarmas/reglas/", {ADM}),
    ("/api/v1/auditoria/", {SUP, ADM}),
    ("/api/v1/inspecciones/exportar/", {SUP, ADM}),
    ("/api/v1/monitoreo/equipos/", {OP, SUP, ADM}),
    ("/api/v1/equipos/", {ADM}),
    ("/api/v1/monitoreo/turno/", {OP, SUP, ADM}),
    ("/api/v1/lotes/en-curso/", {OP, SUP, ADM}),
]


@pytest.mark.django_db
@pytest.mark.parametrize(("ruta", "permitidos"), RUTAS)
@pytest.mark.parametrize("rol", [OP, SUP, ADM])
def test_matriz_de_autorizacion(usuarios, cliente_de, lote, ruta, permitidos, rol):
    respuesta = cliente_de(usuarios[rol]).get(ruta)
    if rol in permitidos:
        assert respuesta.status_code == 200, f"{rol} debería acceder a {ruta}"
    else:
        assert respuesta.status_code == 403, f"{rol} no debería acceder a {ruta}"
        assert respuesta.data["detalle"] == "No tiene permisos para realizar esta acción"
        assert RegistroAuditoria.objects.filter(accion=Accion.ACCESO_DENEGADO, usuario=usuarios[rol]).exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("ruta", "cuerpo"),
    [
        ("/api/v1/recetas/", {"nombre": "X", "limite_min": 1, "limite_max": 2}),
        ("/api/v1/lotes/", {"codigo": "L-1", "receta": 1}),
        ("/api/v1/usuarios/", {"username": "x"}),
    ],
)
@pytest.mark.parametrize("rol", [OP, SUP])
def test_solo_el_administrador_crea_estructura(usuarios, cliente_de, ruta, cuerpo, rol):
    assert cliente_de(usuarios[rol]).post(ruta, cuerpo, format="json").status_code == 403


@pytest.mark.django_db
def test_sin_sesion_ninguna_ruta_entrega_datos(lote):
    from rest_framework.test import APIClient

    cliente = APIClient()
    for ruta, perfiles in RUTAS:
        assert cliente.get(ruta).status_code == 401, ruta
