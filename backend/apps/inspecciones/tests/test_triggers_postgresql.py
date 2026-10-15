"""
Inmutabilidad a nivel de base de datos: se ataca la tabla con SQL
directo, como haría alguien conectado por fuera de la aplicación.
Solo aplica en PostgreSQL, que es donde viven los triggers.
"""

import pytest
from django.db import DatabaseError, connection, transaction

from apps.auditoria.servicios import registrar
from apps.inspecciones.models import Inspeccion

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(connection.vendor != "postgresql", reason="Los triggers existen solo en PostgreSQL"),
]


def _sql(sentencia, parametros):
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(sentencia, parametros)


def test_el_trigger_impide_cambiar_la_medicion(ingresar):
    inspeccion_id = ingresar(angulo_salida="45").data["id"]
    with pytest.raises(DatabaseError, match="no se modifican"):
        _sql("UPDATE inspeccion SET estado = 'APROBADO' WHERE id = %s", [inspeccion_id])
    with pytest.raises(DatabaseError, match="no se modifican"):
        _sql("UPDATE inspeccion SET angulo_salida = 10 WHERE id = %s", [inspeccion_id])


def test_el_trigger_impide_borrar(ingresar):
    inspeccion_id = ingresar().data["id"]
    with pytest.raises(DatabaseError, match="no se eliminan"):
        _sql("DELETE FROM inspeccion WHERE id = %s", [inspeccion_id])
    assert Inspeccion.objects.filter(pk=inspeccion_id).exists()


def test_la_retencion_solo_avanza_en_un_sentido(ingresar, usuarios):
    from apps.core.roles import CodigoRol

    operador = usuarios[CodigoRol.OPERADOR]
    inspeccion_id = ingresar(operador=operador.username).data["id"]
    # Permitido: desvincular al operador y registrar la evidencia una vez.
    _sql("UPDATE inspeccion SET operador_id = NULL WHERE id = %s", [inspeccion_id])
    _sql("UPDATE inspeccion SET uri_evidencia = 'a.png' WHERE id = %s", [inspeccion_id])
    # Prohibido: volver a asignar operador o reemplazar la evidencia.
    with pytest.raises(DatabaseError, match="solo puede desvincularse"):
        _sql("UPDATE inspeccion SET operador_id = %s WHERE id = %s", [operador.pk, inspeccion_id])
    with pytest.raises(DatabaseError, match="solo se registra una vez"):
        _sql("UPDATE inspeccion SET uri_evidencia = 'b.png' WHERE id = %s", [inspeccion_id])


def test_la_bitacora_es_de_solo_anexado_en_la_base():
    entrada = registrar("ALTA", "prueba", 1)
    with pytest.raises(DatabaseError, match="solo anexado"):
        _sql("UPDATE auditoria SET detalle = 'alterado' WHERE id = %s", [entrada.pk])
    with pytest.raises(DatabaseError, match="solo anexado"):
        _sql("DELETE FROM auditoria WHERE id = %s", [entrada.pk])
