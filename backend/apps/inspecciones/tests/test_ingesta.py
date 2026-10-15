"""Pruebas de integración de la interfaz de ingesta."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.auditoria.models import Accion, RegistroAuditoria
from apps.captura import credenciales
from apps.inspecciones.models import Inspeccion

URL = "/api/v1/ingesta/inspecciones/"
pytestmark = pytest.mark.django_db


def test_registro_valido_crea_la_inspeccion_con_los_limites_copiados(ingresar):
    respuesta = ingresar(angulo_salida="182.40")
    assert respuesta.status_code == 201
    assert respuesta.data["estado"] == "APROBADO"
    assert respuesta.data["reenvio"] is False
    inspeccion = Inspeccion.objects.get(pk=respuesta.data["id"])
    assert inspeccion.limite_min_aplicado == 170
    assert inspeccion.limite_max_aplicado == 190
    assert inspeccion.metricas["exit_angle_deg"] == 182.4


def test_el_reenvio_no_duplica_y_devuelve_el_existente(cliente_planta, payload):
    datos = payload()
    primera = cliente_planta.post(URL, datos, format="json")
    segunda = cliente_planta.post(URL, datos, format="json")
    assert primera.status_code == 201
    assert segunda.status_code == 200
    assert segunda.data["reenvio"] is True
    assert segunda.data["id"] == primera.data["id"]
    assert Inspeccion.objects.count() == 1


def test_angulo_con_mas_decimales_se_redondea_a_centesimas(ingresar):
    respuesta = ingresar(angulo_salida="182.456")
    assert Inspeccion.objects.get(pk=respuesta.data["id"]).angulo_salida == Decimal("182.46")


@pytest.mark.parametrize("angulo", ["-0.01", "360.01", "999", "NaN", "abc"])
def test_angulo_fuera_de_rango_se_rechaza_con_el_mensaje_literal(ingresar, angulo):
    respuesta = ingresar(angulo_salida=angulo)
    assert respuesta.status_code == 400
    assert respuesta.data["detalle"] == "El ángulo de salida debe estar entre 0 y 360 grados"
    assert Inspeccion.objects.count() == 0


@pytest.mark.parametrize("campo", ["numero_gatillo", "fecha_hora", "codigo_lote", "angulo_salida"])
def test_campo_obligatorio_ausente(cliente_planta, payload, campo):
    datos = payload()
    del datos[campo]
    respuesta = cliente_planta.post(URL, datos, format="json")
    assert respuesta.status_code == 400
    assert respuesta.data["detalle"] == f"Falta el campo obligatorio ({campo})"


def test_fecha_futura_se_rechaza(ingresar):
    futura = (timezone.localtime() + timedelta(hours=1)).replace(microsecond=0).isoformat()
    respuesta = ingresar(fecha_hora=futura)
    assert respuesta.status_code == 400
    assert respuesta.data["detalle"] == "La fecha de la inspección no puede ser futura"


def test_fecha_sin_huso_horario_se_rechaza(ingresar):
    respuesta = ingresar(fecha_hora="2026-10-01T10:00:00")
    assert respuesta.status_code == 400
    assert respuesta.data["detalle"] == "La fecha debe incluir el huso horario (ISO 8601)"


def test_lote_no_registrado(ingresar):
    respuesta = ingresar(codigo_lote="NO-EXISTE")
    assert respuesta.status_code == 400
    assert respuesta.data["detalle"] == "El lote indicado no está registrado"


def test_campo_desconocido_se_rechaza(ingresar):
    respuesta = ingresar(estado="APROBADO")
    assert respuesta.status_code == 400
    assert "estado" in respuesta.data["errores"]


def test_confianza_baja_queda_no_concluyente(ingresar):
    respuesta = ingresar(confianza_angulo="BAJA", angulo_salida="181")
    assert respuesta.data["estado"] == "NO_CONCLUYENTE"


@pytest.mark.parametrize(
    "cabecera",
    ["", "ClaveServicio ", "ClaveServicio aza_000000000000_falsa", "Bearer cualquiera", "ClaveServicio ' OR 1=1 --"],
)
def test_credencial_invalida_rechaza_y_queda_registrada(payload, cabecera):
    cliente = APIClient()
    if cabecera:
        cliente.credentials(HTTP_AUTHORIZATION=cabecera)
    respuesta = cliente.post(URL, payload(), format="json")
    assert respuesta.status_code == 401
    assert respuesta.data["detalle"] == "Credencial de servicio no válida"
    assert Inspeccion.objects.count() == 0
    assert RegistroAuditoria.objects.filter(accion=Accion.CREDENCIAL_RECHAZADA).exists()


def test_credencial_revocada_deja_de_funcionar(cliente_planta, equipo_y_clave, payload):
    equipo, _ = equipo_y_clave
    credenciales.revocar(equipo)
    assert cliente_planta.post(URL, payload(), format="json").status_code == 401


def test_una_sesion_de_usuario_no_sirve_para_la_ingesta(usuarios, payload):
    from apps.core.roles import CodigoRol

    cliente = APIClient()
    cliente.force_login(usuarios[CodigoRol.ADMINISTRADOR])  # sesión real, no autenticación forzada
    respuesta = cliente.post(URL, payload(), format="json")
    assert respuesta.status_code == 401


def test_la_credencial_de_servicio_no_sirve_fuera_de_la_ingesta(cliente_planta):
    assert cliente_planta.get("/api/v1/inspecciones/").status_code in (401, 403)
    assert cliente_planta.get("/api/v1/usuarios/").status_code in (401, 403)


def test_sin_version_vigente_queda_sin_receta(ingresar, receta):
    receta.versiones.update(vigente_desde=timezone.now() - timedelta(minutes=1))
    respuesta = ingresar()
    assert respuesta.data["estado"] == "SIN_RECETA"
    inspeccion = Inspeccion.objects.get(pk=respuesta.data["id"])
    assert inspeccion.version_receta is None
    assert inspeccion.limite_min_aplicado is None


def test_receta_informada_distinta_a_la_del_lote(ingresar):
    respuesta = ingresar(receta="Otra receta")
    assert respuesta.status_code == 400
    assert respuesta.data["detalle"] == "La receta informada no corresponde a la receta del lote"


@pytest.mark.parametrize(
    ("informada", "estado"),
    [
        ("ALTA (2/3)", "APROBADO"),
        ("MEDIA (solo D)", "APROBADO"),
        ("BAJA (solo C)", "NO_CONCLUYENTE"),
        ("NO DETECTADO", "NO_CONCLUYENTE"),
    ],
)
def test_confianza_con_el_formato_del_sistema_de_captura(ingresar, informada, estado):
    respuesta = ingresar(angulo_salida="180", confianza_salida=informada)
    assert respuesta.status_code == 201
    assert respuesta.data["estado"] == estado


@pytest.mark.parametrize("informada", ["SIN_CIRCULO", "SIN_FONDO_PREVIO", "SIN_SENAL"])
def test_las_fallas_de_medicion_del_angulo_quedan_no_concluyentes(ingresar, informada):
    respuesta = ingresar(angulo_salida="180", confianza_angulo=informada)
    assert respuesta.status_code == 201
    assert respuesta.data["estado"] == "NO_CONCLUYENTE"


def test_un_batch_sin_medicion_se_registra_no_concluyente_en_vez_de_perderse(ingresar):
    respuesta = ingresar(angulo_salida=None, confianza_salida="NO DETECTADO", confianza_angulo="SIN_CIRCULO")
    assert respuesta.status_code == 201
    assert respuesta.data["estado"] == "NO_CONCLUYENTE"
    assert Inspeccion.objects.get(pk=respuesta.data["id"]).angulo_salida is None


def test_el_angulo_debe_enviarse_aunque_sea_nulo(cliente_planta, payload):
    datos = payload()
    del datos["angulo_salida"]
    respuesta = cliente_planta.post(URL, datos, format="json")
    assert respuesta.status_code == 400
    assert respuesta.data["errores"]["angulo_salida"] == ["Falta el campo obligatorio (angulo_salida)"]


def test_un_lote_cerrado_no_recibe_inspecciones_posteriores_a_su_cierre(lote, ingresar):
    lote.fecha_termino = timezone.now() - timedelta(hours=1)
    lote.save()
    posterior = ingresar()
    assert posterior.status_code == 400
    assert posterior.data["codigo"] == "lote_cerrado"

    # Lo medido antes del cierre sí entra: es un envío atrasado por la cola local.
    anterior = (timezone.localtime() - timedelta(hours=2)).replace(microsecond=0).isoformat()
    assert ingresar(fecha_hora=anterior).status_code == 201
