"""Expediente de lote."""

import pytest

from apps.auditoria.models import Accion, RegistroAuditoria
from apps.core.roles import CodigoRol
from conftest import despues_del_cambio

pytestmark = pytest.mark.django_db


def test_expediente_lista_cronologicamente_con_limites_historicos(cliente_de, usuarios, admin, receta, ingresar):
    ingresar(angulo_salida="171")
    cliente_de(admin).post(
        f"/api/v1/recetas/{receta.pk}/nueva-version/", {"limite_min": "175", "limite_max": "188"}, format="json"
    )
    ingresar(angulo_salida="171", fecha_hora=despues_del_cambio())

    respuesta = cliente_de(usuarios[CodigoRol.SUPERVISOR]).get("/api/v1/expedientes/l-prueba-001/")
    assert respuesta.status_code == 200
    assert respuesta.data["lote"]["total"] == 2
    primera, segunda = respuesta.data["inspecciones"]
    assert primera["fecha_hora"] <= segunda["fecha_hora"]
    assert (primera["limite_min_aplicado"], primera["estado"]) == (170, "APROBADO")
    assert (segunda["limite_min_aplicado"], segunda["estado"]) == (175, "RECHAZADO")


def test_lote_inexistente(cliente_de, usuarios):
    respuesta = cliente_de(usuarios[CodigoRol.SUPERVISOR]).get("/api/v1/expedientes/NO-EXISTE/")
    assert respuesta.status_code == 404
    assert respuesta.data["detalle"] == "No existe un lote con ese código"


def test_exportar_expediente_queda_en_bitacora(cliente_de, usuarios, ingresar):
    ingresar()
    supervisor = usuarios[CodigoRol.SUPERVISOR]
    respuesta = cliente_de(supervisor).get("/api/v1/expedientes/L-PRUEBA-001/exportar/")
    assert respuesta.status_code == 200
    assert "Expediente de lote;L-PRUEBA-001" in respuesta.content.decode("utf-8-sig")
    entrada = RegistroAuditoria.objects.get(accion=Accion.EXPORTACION, entidad="lote")
    assert entrada.usuario == supervisor
