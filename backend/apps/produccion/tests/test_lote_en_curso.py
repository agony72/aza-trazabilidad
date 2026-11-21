"""Lote en curso: el operador lo cambia desde la planta y los resultados lo siguen por la hora."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.auditoria.models import Accion, RegistroAuditoria
from apps.core.roles import CodigoRol
from apps.core.turnos import inicio_del_turno
from apps.inspecciones.models import Inspeccion
from apps.produccion.models import Lote
from apps.recetas.models import Receta

pytestmark = pytest.mark.django_db

URL = "/api/v1/lotes/en-curso/"
URL_CERRAR = "/api/v1/lotes/en-curso/cerrar/"
URL_INGESTA = "/api/v1/ingesta/inspecciones/"


@pytest.fixture
def operador(usuarios, cliente_de):
    return cliente_de(usuarios[CodigoRol.OPERADOR])


def test_el_operador_inicia_un_lote_y_el_anterior_se_cierra(operador, lote, receta):
    respuesta = operador.post(URL, {"receta": receta.pk}, format="json")
    assert respuesta.status_code == 201
    nuevo = Lote.objects.get(codigo=respuesta.data["codigo"])
    lote.refresh_from_db()
    assert lote.fecha_termino == nuevo.fecha_inicio
    assert Lote.objects.filter(fecha_termino__isnull=True).count() == 1
    assert nuevo.codigo == f"L-{timezone.localtime():%y%m}-001"
    acciones = set(RegistroAuditoria.objects.filter(entidad="lote").values_list("accion", flat=True))
    assert {Accion.ALTA, Accion.MODIFICACION} <= acciones


def test_el_codigo_automatico_sigue_el_correlativo_del_mes(operador, receta):
    operador.post(URL, {"receta": receta.pk}, format="json")
    segunda = operador.post(URL, {"receta": receta.pk}, format="json")
    assert segunda.data["codigo"] == f"L-{timezone.localtime():%y%m}-002"


def test_se_puede_indicar_el_codigo_de_la_orden(operador, receta):
    respuesta = operador.post(URL, {"receta": receta.pk, "codigo": "op-4512"}, format="json")
    assert respuesta.status_code == 201
    assert respuesta.data["codigo"] == "OP-4512"


def test_codigo_repetido_no_cierra_el_lote_en_curso(operador, lote, receta):
    respuesta = operador.post(URL, {"receta": receta.pk, "codigo": lote.codigo}, format="json")
    assert respuesta.status_code == 400
    assert respuesta.data["detalle"] == "Ya existe un lote con ese código"
    lote.refresh_from_db()
    assert lote.fecha_termino is None


def test_una_receta_desactivada_no_inicia_lote(operador, receta):
    Receta.objects.filter(pk=receta.pk).update(activa=False)
    respuesta = operador.post(URL, {"receta": receta.pk}, format="json")
    assert respuesta.status_code == 400
    assert respuesta.data["detalle"] == "La receta seleccionada está desactivada"


def test_cerrar_el_lote_en_curso_sin_abrir_otro(operador, lote):
    respuesta = operador.post(URL_CERRAR, format="json")
    assert respuesta.status_code == 200
    lote.refresh_from_db()
    assert lote.fecha_termino is not None
    otra_vez = operador.post(URL_CERRAR, format="json")
    assert otra_vez.status_code == 404
    assert otra_vez.data["codigo"] == "sin_lote_en_curso"


def test_consultar_el_lote_en_curso(operador, lote):
    assert operador.get(URL).data["codigo"] == lote.codigo
    operador.post(URL_CERRAR, format="json")
    assert operador.get(URL).data is None


def test_el_administrador_que_registra_un_lote_sin_fecha_reemplaza_al_en_curso(admin, cliente_de, lote, receta):
    respuesta = cliente_de(admin).post("/api/v1/lotes/", {"codigo": "L-ADM-1", "receta": receta.pk}, format="json")
    assert respuesta.status_code == 201
    lote.refresh_from_db()
    assert lote.fecha_termino is not None


def test_un_resultado_sin_lote_queda_en_el_lote_en_curso_a_su_hora(operador, lote, receta, cliente_planta, payload):
    nuevo = operador.post(URL, {"receta": receta.pk}, format="json").data
    # Medido antes del cambio de lote pero recibido después, por ejemplo tras un corte de red.
    atrasado = cliente_planta.post(URL_INGESTA, payload(codigo_lote=""), format="json")
    al_dia = cliente_planta.post(
        URL_INGESTA,
        payload(codigo_lote="", fecha_hora=timezone.localtime().replace(microsecond=0).isoformat()),
        format="json",
    )
    assert atrasado.status_code == 201
    assert al_dia.status_code == 201
    assert Inspeccion.objects.get(pk=atrasado.data["id"]).batch.lote == lote
    assert Inspeccion.objects.get(pk=al_dia.data["id"]).batch.lote.codigo == nuevo["codigo"]


def test_sin_lote_en_curso_el_resultado_se_rechaza_con_su_codigo(cliente_planta, payload, lote):
    Lote.objects.filter(pk=lote.pk).update(fecha_termino=timezone.now() - timedelta(hours=1))
    respuesta = cliente_planta.post(URL_INGESTA, payload(codigo_lote=""), format="json")
    assert respuesta.status_code == 400
    assert respuesta.data["codigo"] == "sin_lote_en_curso"
    assert Inspeccion.objects.count() == 0


def test_la_planta_consulta_el_lote_en_curso_con_su_tolerancia(cliente_planta, lote):
    respuesta = cliente_planta.get("/api/v1/ingesta/lote-en-curso/")
    assert respuesta.status_code == 200
    assert respuesta.data["lote"] == lote.codigo
    assert respuesta.data["limite_min"] == 170
    Lote.objects.filter(pk=lote.pk).update(fecha_termino=timezone.now())
    assert cliente_planta.get("/api/v1/ingesta/lote-en-curso/").status_code == 404


def test_la_pantalla_de_planta_informa_el_lote_en_curso(operador, lote):
    datos = operador.get("/api/v1/monitoreo/vigente/").data
    assert datos["lote_en_curso"]["codigo"] == lote.codigo
    operador.post(URL_CERRAR, format="json")
    assert operador.get("/api/v1/monitoreo/vigente/").data["lote_en_curso"] is None


def test_resultados_del_turno_solo_cuentan_el_turno_actual(operador, cliente_planta, payload):
    desde = inicio_del_turno(timezone.now())
    antes = timezone.localtime(desde - timedelta(hours=1)).replace(microsecond=0).isoformat()
    ahora = timezone.localtime(max(desde, timezone.now() - timedelta(seconds=1))).isoformat()
    cliente_planta.post(URL_INGESTA, payload(fecha_hora=antes), format="json")
    cliente_planta.post(URL_INGESTA, payload(fecha_hora=ahora, angulo_salida="300.00"), format="json")
    datos = operador.get("/api/v1/monitoreo/turno/").data
    assert datos["total"] == 1
    assert datos["rechazados"] == 1
    assert [fila["estado"] for fila in datos["resultados"]] == ["RECHAZADO"]


def test_la_respuesta_al_registrar_un_lote_no_depende_de_los_filtros_de_la_url(admin, cliente_de, receta):
    respuesta = cliente_de(admin).post(
        "/api/v1/lotes/?codigo=OTRO&en_curso=false", {"codigo": "L-ADM-2", "receta": receta.pk}, format="json"
    )
    assert respuesta.status_code == 201
    assert respuesta.data["codigo"] == "L-ADM-2"


def test_filtros_del_listado_de_lotes(admin, cliente_de, lote, receta):
    cliente = cliente_de(admin)
    cerrado = Lote.objects.create(
        codigo="L-VIEJO-9",
        receta=receta,
        fecha_inicio=timezone.now() - timedelta(days=40),
        fecha_termino=timezone.now() - timedelta(days=39),
    )

    def codigos(consulta):
        return {fila["codigo"] for fila in cliente.get(f"/api/v1/lotes/?{consulta}").data["resultados"]}

    assert codigos("codigo=viejo") == {cerrado.codigo}
    assert codigos("en_curso=true") == {lote.codigo}
    assert codigos("en_curso=false") == {cerrado.codigo}
    assert codigos(f"receta={receta.pk}") == {lote.codigo, cerrado.codigo}
    assert codigos("receta=abc") == {lote.codigo, cerrado.codigo}
