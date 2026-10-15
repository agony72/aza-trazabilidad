"""Bitácora de auditoría de solo anexado."""

import pytest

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
