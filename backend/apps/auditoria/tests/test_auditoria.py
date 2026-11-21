"""Bitácora de auditoría de solo anexado."""

import pytest
from django.utils import timezone

from apps.auditoria.models import Accion, RegistroAuditoria
from apps.auditoria.servicios import registrar
from apps.core.inmutable import RegistroInmutableError
from apps.core.roles import CodigoRol

pytestmark = pytest.mark.django_db


def test_la_bitacora_no_admite_edicion_ni_borrado():
    entrada = registrar(Accion.ALTA, "prueba", 1)
    entrada.detalle = "alterado"
    with pytest.raises(RegistroInmutableError):
        entrada.save()
    with pytest.raises(RegistroInmutableError):
        entrada.delete()
    with pytest.raises(RegistroInmutableError):
        RegistroAuditoria.objects.all().delete()


def test_cada_consulta_a_la_bitacora_queda_registrada(cliente_de, usuarios):
    supervisor = usuarios[CodigoRol.SUPERVISOR]
    cliente_de(supervisor).get("/api/v1/auditoria/", {"accion": "ALTA"})
    entrada = RegistroAuditoria.objects.get(accion=Accion.CONSULTA_BITACORA)
    assert entrada.usuario == supervisor
    assert entrada.valor_nuevo == {"accion": "ALTA"}


def test_los_secretos_nunca_llegan_a_la_bitacora():
    entrada = registrar(Accion.MODIFICACION, "usuario", 1, despues={"password": "Secreta#2026", "nombre": "x"})
    assert entrada.valor_nuevo["password"] == "[omitido]"


def test_la_ip_de_origen_no_se_toma_de_una_cabecera_falsificada(cliente_de, usuarios):
    cliente = cliente_de(usuarios[CodigoRol.SUPERVISOR])
    cliente.get("/api/v1/auditoria/", HTTP_X_FORWARDED_FOR="6.6.6.6")
    entrada = RegistroAuditoria.objects.get(accion=Accion.CONSULTA_BITACORA)
    assert entrada.origen_ip == "127.0.0.1"


def ids_de(respuesta):
    return [fila["id"] for fila in respuesta.data["resultados"]]


def test_los_filtros_de_la_bitacora_combinan_usuario_entidad_y_accion(cliente_de, usuarios):
    supervisor = usuarios[CodigoRol.SUPERVISOR]
    admin = usuarios[CodigoRol.ADMINISTRADOR]
    buscada = registrar(Accion.ALTA, "lote", 1, usuario=admin)
    registrar(Accion.ALTA, "receta", 1, usuario=admin)
    registrar(Accion.MODIFICACION, "lote", 1, usuario=admin)
    registrar(Accion.ALTA, "lote", 2, usuario=supervisor)

    respuesta = cliente_de(supervisor).get(
        "/api/v1/auditoria/", {"usuario": admin.username, "entidad": "lote", "accion": "ALTA"}
    )
    assert respuesta.status_code == 200
    assert ids_de(respuesta) == [buscada.pk]


def test_el_filtro_por_fechas_incluye_el_dia_de_termino(cliente_de, usuarios):
    hoy = timezone.localdate()
    registro = registrar(Accion.ALTA, "lote", 1)
    cliente = cliente_de(usuarios[CodigoRol.SUPERVISOR])
    assert registro.pk in ids_de(cliente.get("/api/v1/auditoria/", {"desde": hoy, "hasta": hoy}))
    assert ids_de(cliente.get("/api/v1/auditoria/", {"hasta": hoy.replace(year=hoy.year - 1)})) == []


@pytest.mark.parametrize(
    "filtros",
    [
        {"desde": "2026-11-20", "hasta": "2026-11-01"},
        {"accion": "INVENTADA"},
        {"usuario": "Con Espacios"},
        {"entidad": "lote;DROP"},
        {"desde": "20-11-2026"},
    ],
)
def test_un_filtro_mal_formado_se_rechaza(cliente_de, usuarios, filtros):
    assert cliente_de(usuarios[CodigoRol.SUPERVISOR]).get("/api/v1/auditoria/", filtros).status_code == 400


def test_el_operador_no_ve_la_bitacora_y_el_intento_queda_registrado(cliente_de, usuarios):
    operador = usuarios[CodigoRol.OPERADOR]
    assert cliente_de(operador).get("/api/v1/auditoria/").status_code == 403
    assert RegistroAuditoria.objects.filter(accion=Accion.ACCESO_DENEGADO, usuario=operador).exists()
