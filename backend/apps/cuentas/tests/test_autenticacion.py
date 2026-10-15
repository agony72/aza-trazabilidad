"""Autenticación, bloqueo por intentos fallidos y política de claves."""

import time

import pytest
from rest_framework.test import APIClient

from apps.auditoria.models import Accion, RegistroAuditoria
from apps.core.roles import CodigoRol
from apps.cuentas.middleware import CLAVE_INICIO_SESION, CLAVE_ULTIMA_ACTIVIDAD
from apps.cuentas.models import Usuario
from conftest import CLAVE_VALIDA

pytestmark = pytest.mark.django_db
LOGIN = "/api/v1/auth/inicio-sesion/"


def _cliente_con_csrf():
    cliente = APIClient(enforce_csrf_checks=True)
    token = cliente.get("/api/v1/auth/csrf/").data["csrf"]
    cliente.credentials(HTTP_X_CSRFTOKEN=token)
    return cliente


def test_inicio_de_sesion_correcto_entrega_perfil_y_capacidades(crear_usuario):
    crear_usuario("operador.uno", CodigoRol.OPERADOR)
    respuesta = _cliente_con_csrf().post(LOGIN, {"username": "operador.uno", "password": CLAVE_VALIDA}, format="json")
    assert respuesta.status_code == 200
    assert respuesta.data["rol"]["codigo"] == "OPERADOR"
    assert "resultado_vigente" in respuesta.data["capacidades"]
    assert "administrar_usuarios" not in respuesta.data["capacidades"]
    assert RegistroAuditoria.objects.filter(accion=Accion.INICIO_SESION).count() == 1


def test_la_cookie_de_sesion_es_httponly(crear_usuario):
    crear_usuario("operador.uno")
    cliente = _cliente_con_csrf()
    respuesta = cliente.post(LOGIN, {"username": "operador.uno", "password": CLAVE_VALIDA}, format="json")
    cookie = respuesta.cookies["aza_sesion"]
    assert cookie["httponly"]
    assert cookie["samesite"] == "Lax"


def test_sin_token_csrf_el_inicio_de_sesion_se_rechaza(crear_usuario):
    crear_usuario("operador.uno")
    cliente = APIClient(enforce_csrf_checks=True)
    respuesta = cliente.post(LOGIN, {"username": "operador.uno", "password": CLAVE_VALIDA}, format="json")
    assert respuesta.status_code == 403


@pytest.mark.parametrize("usuario", ["operador.uno", "no.existe"])
def test_el_mensaje_de_error_no_revela_si_el_usuario_existe(crear_usuario, usuario):
    crear_usuario("operador.uno")
    respuesta = _cliente_con_csrf().post(LOGIN, {"username": usuario, "password": "Incorrecta#123"}, format="json")
    assert respuesta.status_code == 400
    assert respuesta.data["detalle"] == "Usuario o clave incorrectos"


def test_cinco_intentos_fallidos_bloquean_la_cuenta(crear_usuario):
    crear_usuario("operador.uno")
    cliente = _cliente_con_csrf()
    for _ in range(4):
        assert cliente.post(LOGIN, {"username": "operador.uno", "password": "x"}, format="json").status_code == 400
    quinto = cliente.post(LOGIN, {"username": "operador.uno", "password": "x"}, format="json")
    assert quinto.status_code == 429
    assert quinto.json()["detalle"] == "Cuenta bloqueada temporalmente por intentos fallidos"
    # Ni siquiera la clave correcta entra mientras dura el bloqueo.
    correcto = cliente.post(LOGIN, {"username": "operador.uno", "password": CLAVE_VALIDA}, format="json")
    assert correcto.status_code == 429
    assert RegistroAuditoria.objects.filter(accion=Accion.BLOQUEO_CUENTA).exists()
    assert RegistroAuditoria.objects.filter(accion=Accion.INTENTO_FALLIDO).count() >= 5


def test_usuario_desactivado_no_puede_entrar(crear_usuario):
    crear_usuario("operador.uno", is_active=False)
    respuesta = _cliente_con_csrf().post(LOGIN, {"username": "operador.uno", "password": CLAVE_VALIDA}, format="json")
    assert respuesta.status_code == 400


def test_sin_sesion_la_api_responde_401():
    assert APIClient().get("/api/v1/auth/sesion/").status_code == 401


def test_cierre_de_sesion_invalida_la_sesion(crear_usuario):
    crear_usuario("operador.uno")
    cliente = _cliente_con_csrf()
    inicio = cliente.post(LOGIN, {"username": "operador.uno", "password": CLAVE_VALIDA}, format="json")
    cliente.credentials(HTTP_X_CSRFTOKEN=inicio.data["csrf"])
    assert cliente.post("/api/v1/auth/cierre-sesion/").status_code == 204
    assert cliente.get("/api/v1/auth/sesion/").status_code == 401


def test_las_claves_se_guardan_con_hash_y_nunca_en_claro(crear_usuario):
    usuario = crear_usuario("operador.uno")
    assert CLAVE_VALIDA not in usuario.password
    assert usuario.check_password(CLAVE_VALIDA)


@pytest.mark.parametrize(
    ("clave", "mensaje"),
    [
        ("1234", "No se admiten claves numéricas de cuatro dígitos."),
        ("Corta#1", "La clave debe tener al menos 12 caracteres."),
        ("sinmayusculas#2026", "La clave debe incluir al menos una letra mayúscula."),
        ("SINMINUSCULAS#2026", "La clave debe incluir al menos una letra minúscula."),
        ("SinNumeros#Clave", "La clave debe incluir al menos un número."),
        ("SinEspecial2026x", "La clave debe incluir al menos un carácter especial."),
    ],
)
def test_politica_de_claves_indica_que_condicion_falta(cliente_de, admin, clave, mensaje):
    respuesta = cliente_de(admin).post(
        "/api/v1/usuarios/",
        {
            "username": "nuevo.usuario",
            "nombre": "Nuevo",
            "rol": "OPERADOR",
            "password": clave,
            "password_confirmacion": clave,
        },
        format="json",
    )
    assert respuesta.status_code == 400
    assert mensaje in respuesta.data["errores"]["password"]
    assert not Usuario.objects.filter(username="nuevo.usuario").exists()


def test_alta_de_usuario_queda_en_la_bitacora(cliente_de, admin):
    respuesta = cliente_de(admin).post(
        "/api/v1/usuarios/",
        {
            "username": "nuevo.usuario",
            "nombre": "Nuevo",
            "rol": "SUPERVISOR",
            "password": CLAVE_VALIDA,
            "password_confirmacion": CLAVE_VALIDA,
        },
        format="json",
    )
    assert respuesta.status_code == 201
    entrada = RegistroAuditoria.objects.get(accion=Accion.ALTA, entidad="usuario")
    assert entrada.usuario == admin
    assert "password" not in (entrada.valor_nuevo or {})


def test_los_usuarios_no_se_borran_se_desactivan(cliente_de, admin, usuarios):
    operador = usuarios[CodigoRol.OPERADOR]
    cliente = cliente_de(admin)
    assert cliente.delete(f"/api/v1/usuarios/{operador.pk}/").status_code == 405
    assert cliente.post(f"/api/v1/usuarios/{operador.pk}/desactivar/").status_code == 200
    operador.refresh_from_db()
    assert operador.is_active is False


def test_el_administrador_no_puede_desactivarse_a_si_mismo(cliente_de, admin):
    respuesta = cliente_de(admin).post(f"/api/v1/usuarios/{admin.pk}/desactivar/")
    assert respuesta.status_code == 400
    assert respuesta.data["detalle"] == "No puede desactivar su propia cuenta"


def _sesion_iniciada(crear_usuario):
    crear_usuario("operador.uno")
    cliente = _cliente_con_csrf()
    assert cliente.post(LOGIN, {"username": "operador.uno", "password": CLAVE_VALIDA}, format="json").status_code == 200
    return cliente


def _mover_reloj(cliente, clave, segundos_atras):
    sesion = cliente.session
    sesion[clave] = int(time.time()) - segundos_atras
    sesion.save()


def test_la_sesion_dura_como_maximo_un_turno_aunque_haya_actividad(crear_usuario):
    cliente = _sesion_iniciada(crear_usuario)
    _mover_reloj(cliente, CLAVE_INICIO_SESION, 8 * 3600 + 60)
    assert cliente.get("/api/v1/auth/sesion/").status_code in (401, 403)
    cierre = RegistroAuditoria.objects.get(accion=Accion.CIERRE_INACTIVIDAD)
    assert cierre.detalle == "duración máxima"


def test_las_consultas_automaticas_no_cuentan_como_actividad(crear_usuario):
    cliente = _sesion_iniciada(crear_usuario)
    _mover_reloj(cliente, CLAVE_ULTIMA_ACTIVIDAD, 10 * 60)
    cliente.get("/api/v1/monitoreo/equipos/", HTTP_X_CONSULTA_AUTOMATICA="1")
    assert time.time() - cliente.session[CLAVE_ULTIMA_ACTIVIDAD] >= 10 * 60

    _mover_reloj(cliente, CLAVE_ULTIMA_ACTIVIDAD, 31 * 60)
    assert cliente.get("/api/v1/monitoreo/equipos/", HTTP_X_CONSULTA_AUTOMATICA="1").status_code in (401, 403)
    assert RegistroAuditoria.objects.get(accion=Accion.CIERRE_INACTIVIDAD).detalle == "inactividad"
