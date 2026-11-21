"""Claves de servicio de los equipos de planta y su administración."""

import pytest

from apps.auditoria.models import Accion, RegistroAuditoria
from apps.captura import credenciales
from apps.captura.models import EquipoCaptura
from apps.core.roles import CodigoRol

URL_EQUIPOS = "/api/v1/equipos/"


def test_la_clave_tiene_el_formato_esperado_y_solo_se_guarda_su_hash(equipo_y_clave):
    equipo, clave = equipo_y_clave
    formato, prefijo, secreto = clave.split("_", 2)
    equipo.refresh_from_db()
    assert formato == "aza"
    assert equipo.prefijo_clave == prefijo
    assert equipo.hash_clave == credenciales.hash_de(secreto)
    assert secreto not in equipo.hash_clave
    assert credenciales.verificar(clave) == equipo


def test_emitir_otra_clave_invalida_la_anterior(equipo_y_clave):
    equipo, clave_anterior = equipo_y_clave
    clave_nueva = credenciales.emitir_clave(equipo)
    assert credenciales.verificar(clave_anterior) is None
    assert credenciales.verificar(clave_nueva) == equipo


@pytest.mark.parametrize(
    "alterar",
    [
        lambda clave: clave.replace("aza_", "otro_", 1),
        lambda clave: clave[:-1] + ("A" if clave[-1] != "A" else "B"),
        lambda clave: clave.rsplit("_", 1)[0],
        lambda clave: "aza_000000000000_" + clave.split("_", 2)[2],
        lambda clave: "",
    ],
    ids=["otro formato", "secreto cambiado", "sin secreto", "prefijo inexistente", "vacía"],
)
def test_una_clave_alterada_no_se_acepta(equipo_y_clave, alterar):
    assert credenciales.verificar(alterar(equipo_y_clave[1])) is None


def test_revocar_borra_el_hash_y_volver_a_emitir_reactiva_el_equipo(equipo_y_clave):
    equipo, clave = equipo_y_clave
    credenciales.revocar(equipo)
    equipo.refresh_from_db()
    assert not equipo.activo
    assert equipo.hash_clave == ""
    assert equipo.prefijo_clave is None
    assert credenciales.verificar(clave) is None

    clave_nueva = credenciales.emitir_clave(equipo)
    equipo.refresh_from_db()
    assert equipo.activo
    assert equipo.revocado_en is None
    assert credenciales.verificar(clave_nueva) == equipo


def test_la_emision_y_la_revocacion_quedan_en_la_bitacora_sin_la_clave(equipo_y_clave):
    equipo, clave = equipo_y_clave
    credenciales.revocar(equipo)
    registros = RegistroAuditoria.objects.filter(entidad="equipo_captura", id_entidad=str(equipo.pk))
    assert set(registros.values_list("accion", flat=True)) == {
        Accion.EMISION_CREDENCIAL,
        Accion.REVOCACION_CREDENCIAL,
    }
    secreto = clave.split("_", 2)[2]
    for registro in registros:
        assert secreto not in str(registro.valor_nuevo)


@pytest.mark.parametrize(
    ("capacidad", "pendientes", "porcentaje"),
    [(None, 5, None), (0, 5, None), (200, 50, 25), (3, 2, 67)],
)
def test_porcentaje_de_la_cola_del_agente(capacidad, pendientes, porcentaje):
    equipo = EquipoCaptura(nombre="Equipo", capacidad_cola=capacidad, pendientes_envio=pendientes)
    assert equipo.porcentaje_cola == porcentaje


def test_el_administrador_registra_un_equipo_y_le_emite_la_clave_una_sola_vez(admin, cliente_de):
    cliente = cliente_de(admin)
    alta = cliente.post(URL_EQUIPOS, {"nombre": "PC línea 2", "descripcion": "Junto al formador"}, format="json")
    assert alta.status_code == 201
    assert alta.data["tiene_clave"] is False

    emision = cliente.post(f"{URL_EQUIPOS}{alta.data['id']}/emitir-clave/")
    assert emision.status_code == 201
    assert emision["Cache-Control"] == "no-store"
    assert emision.data["clave"].startswith(f"aza_{emision.data['prefijo_clave']}_")

    listado = cliente.get(URL_EQUIPOS)
    equipo = next(fila for fila in listado.data["resultados"] if fila["id"] == alta.data["id"])
    assert equipo["tiene_clave"] is True
    assert "clave" not in equipo
    assert "hash_clave" not in equipo


def test_el_administrador_revoca_la_clave_por_la_api(admin, cliente_de, equipo_y_clave):
    equipo, clave = equipo_y_clave
    respuesta = cliente_de(admin).post(f"{URL_EQUIPOS}{equipo.pk}/revocar/")
    assert respuesta.status_code == 200
    assert respuesta.data["activo"] is False
    assert respuesta.data["tiene_clave"] is False
    assert credenciales.verificar(clave) is None


def test_los_campos_de_solo_lectura_se_ignoran_al_registrar_un_equipo(admin, cliente_de):
    respuesta = cliente_de(admin).post(
        URL_EQUIPOS, {"nombre": "PC línea 3", "hash_clave": "x" * 64, "activo": False}, format="json"
    )
    assert respuesta.status_code == 201
    equipo = EquipoCaptura.objects.get(pk=respuesta.data["id"])
    assert equipo.hash_clave == ""
    assert equipo.activo is True


@pytest.mark.parametrize("rol", [CodigoRol.OPERADOR, CodigoRol.SUPERVISOR])
def test_solo_el_administrador_maneja_los_equipos(usuarios, cliente_de, equipo_y_clave, rol):
    cliente = cliente_de(usuarios[rol])
    equipo = equipo_y_clave[0]
    assert cliente.get(URL_EQUIPOS).status_code == 403
    assert cliente.post(URL_EQUIPOS, {"nombre": "Intruso"}, format="json").status_code == 403
    assert cliente.post(f"{URL_EQUIPOS}{equipo.pk}/emitir-clave/").status_code == 403
    assert cliente.post(f"{URL_EQUIPOS}{equipo.pk}/revocar/").status_code == 403
