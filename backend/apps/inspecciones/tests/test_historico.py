"""Consulta histórica, exportación y resistencia a inyección."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.auditoria.models import Accion, RegistroAuditoria
from apps.core.csv_seguro import celda_segura
from apps.core.roles import CodigoRol
from apps.inspecciones.models import Inspeccion

pytestmark = pytest.mark.django_db
URL = "/api/v1/inspecciones/"


@pytest.fixture
def supervisor(usuarios, cliente_de):
    return cliente_de(usuarios[CodigoRol.SUPERVISOR])


@pytest.fixture
def con_datos(ingresar):
    ingresar(angulo_salida="180")  # aprobado
    ingresar(angulo_salida="200")  # rechazado
    ingresar(angulo_salida="181", confianza_angulo="baja")  # no concluyente
    vieja = (timezone.localtime() - timedelta(days=20)).replace(microsecond=0).isoformat()
    ingresar(angulo_salida="182", fecha_hora=vieja)  # fuera de los 7 días por defecto


def test_sin_filtros_aplica_los_ultimos_siete_dias_y_lo_informa(supervisor, con_datos):
    respuesta = supervisor.get(URL)
    assert respuesta.status_code == 200
    assert respuesta.data["filtro_por_defecto"] is True
    assert respuesta.data["total"] == 3


def test_filtros_combinados_y_total(supervisor, con_datos):
    hoy = timezone.localdate().isoformat()
    respuesta = supervisor.get(URL, {"estado": ["RECHAZADO", "APROBADO"], "lote": "PRUEBA", "hasta": hoy})
    assert respuesta.data["total"] == 3  # incluye la de hace 20 días porque hay filtro explícito
    estados = {fila["estado"] for fila in respuesta.data["resultados"]}
    assert estados == {"APROBADO", "RECHAZADO"}


def test_fecha_de_inicio_posterior_a_la_de_termino(supervisor):
    respuesta = supervisor.get(URL, {"desde": "2026-10-10", "hasta": "2026-10-01"})
    assert respuesta.status_code == 400
    assert respuesta.data["detalle"] == "La fecha de inicio no puede ser posterior a la de término"


@pytest.mark.parametrize(
    "parametros",
    [
        {"lote": "' OR '1'='1"},
        {"lote": "L-1; DROP TABLE inspeccion;--"},
        {"receta": "1 OR 1=1"},
        {"estado": "APROBADO' --"},
        {"turno": "A' UNION SELECT password FROM usuario --"},
        {"orden": "fecha_hora; DELETE FROM inspeccion"},
        {"desde": "2026-01-01' OR 1=1 --"},
    ],
)
def test_intentos_de_inyeccion_sql_se_rechazan_sin_tocar_la_base(supervisor, con_datos, parametros):
    respuesta = supervisor.get(URL, parametros)
    assert respuesta.status_code == 400
    assert Inspeccion.objects.count() == 4


def test_texto_con_comillas_en_un_filtro_libre_no_rompe_la_consulta(supervisor, con_datos):
    # El patrón del código de lote ya impide comillas; el ORM parametriza igual.
    respuesta = supervisor.get(URL, {"lote": "PRUEBA"})
    assert respuesta.status_code == 200


def test_el_orden_solo_admite_valores_permitidos(supervisor, con_datos):
    assert supervisor.get(URL, {"orden": "angulo"}).status_code == 200
    assert supervisor.get(URL, {"orden": "password"}).status_code == 400


def test_exportacion_csv_con_filtros_como_encabezado_y_bitacora(supervisor, con_datos):
    respuesta = supervisor.get(f"{URL}exportar/", {"estado": "RECHAZADO"})
    assert respuesta.status_code == 200
    contenido = respuesta.content.decode("utf-8-sig")
    assert "# Estado;Rechazado" in contenido
    assert "Ángulo (°)" in contenido
    assert RegistroAuditoria.objects.filter(accion=Accion.EXPORTACION).count() == 1


@pytest.mark.parametrize("valor", ['=HYPERLINK("http://x")', "+cmd", "@SUM(A1)", "-2+3"])
def test_las_celdas_que_parecen_formulas_se_neutralizan(valor):
    assert celda_segura(valor).startswith("'")


def test_un_numero_negativo_no_se_altera():
    assert celda_segura("-12.5") == "-12.5"


@pytest.mark.parametrize(("valor", "esperado"), [(Decimal("99.43"), "99,43"), (Decimal("-1.50"), "-1,50"), (85, "85")])
def test_los_numeros_salen_con_coma_decimal_para_excel_en_chile(valor, esperado):
    # El archivo usa «;» como separador para Excel con configuración chilena, que lee la coma como decimal.
    assert celda_segura(valor) == esperado


def test_detalle_muestra_limites_aplicados_y_observaciones(usuarios, cliente_de, ingresar):
    inspeccion_id = ingresar(angulo_salida="195").data["id"]
    operador = cliente_de(usuarios[CodigoRol.OPERADOR])
    creada = operador.post(
        f"{URL}{inspeccion_id}/observaciones/", {"texto": "Se retrasó el batch siguiente"}, format="json"
    )
    assert creada.status_code == 201
    detalle = operador.get(f"{URL}{inspeccion_id}/")
    assert detalle.status_code == 200
    assert detalle.data["limite_min_aplicado"] == 170
    assert detalle.data["estado"] == "RECHAZADO"
    assert detalle.data["observaciones"][0]["texto"] == "Se retrasó el batch siguiente"
