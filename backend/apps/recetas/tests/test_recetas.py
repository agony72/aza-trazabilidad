"""Recetas versionadas y trazabilidad del criterio aplicado."""

import pytest

from apps.auditoria.models import Accion, RegistroAuditoria
from apps.core.roles import CodigoRol
from conftest import despues_del_cambio

pytestmark = pytest.mark.django_db
URL = "/api/v1/recetas/"


def _crear(cliente, **cambios):
    datos = {"nombre": "SAE 1018 · 6,5 mm", "descripcion": "", "limite_min": "165", "limite_max": "185", **cambios}
    return cliente.post(URL, datos, format="json")


def test_alta_de_receta_con_version_inicial(cliente_de, admin):
    respuesta = _crear(cliente_de(admin))
    assert respuesta.status_code == 201
    assert respuesta.data["version_vigente"]["numero_version"] == 1
    assert RegistroAuditoria.objects.filter(accion=Accion.ALTA, entidad="receta").exists()


def test_nombre_repetido(cliente_de, admin):
    cliente = cliente_de(admin)
    _crear(cliente)
    respuesta = _crear(cliente, nombre="sae 1018 · 6,5 mm")
    assert respuesta.status_code == 400
    assert respuesta.data["detalle"] == "Ya existe una receta con ese nombre"


@pytest.mark.parametrize(
    ("minimo", "maximo", "mensaje"),
    [
        ("190", "170", "El límite mínimo debe ser menor que el máximo"),
        ("180", "180", "El límite mínimo debe ser menor que el máximo"),
        ("-1", "180", "Los límites deben estar entre 0 y 360 grados"),
        ("10", "361", "Los límites deben estar entre 0 y 360 grados"),
    ],
)
def test_limites_invalidos(cliente_de, admin, minimo, maximo, mensaje):
    respuesta = _crear(cliente_de(admin), limite_min=minimo, limite_max=maximo)
    assert respuesta.status_code == 400
    assert respuesta.data["detalle"] == mensaje


def test_nueva_version_cierra_la_anterior_y_no_altera_el_historico(cliente_de, admin, receta, ingresar):
    antes = ingresar(angulo_salida="171").data
    assert antes["estado"] == "APROBADO"
    cliente = cliente_de(admin)

    impacto = cliente.get(f"{URL}{receta.pk}/impacto/")
    assert impacto.data == {"version_vigente": 1, "inspecciones_evaluadas": 1}

    respuesta = cliente.post(
        f"{URL}{receta.pk}/nueva-version/", {"limite_min": "175", "limite_max": "188"}, format="json"
    )
    assert respuesta.status_code == 200
    versiones = respuesta.data["versiones"]
    assert [v["numero_version"] for v in versiones] == [2, 1]
    assert versiones[1]["vigente_hasta"] is not None and versiones[0]["vigente"] is True

    # La inspección previa conserva su criterio; una nueva con el mismo ángulo se rechaza.
    from apps.inspecciones.models import Inspeccion

    previa = Inspeccion.objects.get(pk=antes["id"])
    assert (previa.limite_min_aplicado, previa.estado) == (170, "APROBADO")
    assert ingresar(angulo_salida="171", fecha_hora=despues_del_cambio()).data["estado"] == "RECHAZADO"
    assert RegistroAuditoria.objects.filter(accion=Accion.NUEVA_VERSION).exists()


def test_receta_no_se_borra_solo_se_desactiva(cliente_de, admin, receta):
    cliente = cliente_de(admin)
    assert cliente.delete(f"{URL}{receta.pk}/").status_code == 405
    respuesta = cliente.post(f"{URL}{receta.pk}/desactivar/")
    assert respuesta.status_code == 200 and respuesta.data["activa"] is False


def test_supervisor_consulta_pero_no_modifica(cliente_de, usuarios, receta):
    supervisor = cliente_de(usuarios[CodigoRol.SUPERVISOR])
    assert supervisor.get(f"{URL}{receta.pk}/").status_code == 200
    respuesta = supervisor.post(
        f"{URL}{receta.pk}/nueva-version/", {"limite_min": "1", "limite_max": "2"}, format="json"
    )
    assert respuesta.status_code == 403
