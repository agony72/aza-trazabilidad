"""Administración de cuentas: edición, cambio de rol, reactivación, clave y filtros."""

import pytest
from rest_framework.test import APIClient

from apps.auditoria.models import Accion, RegistroAuditoria
from apps.core.roles import CodigoRol
from conftest import CLAVE_VALIDA

pytestmark = pytest.mark.django_db
USUARIOS = "/api/v1/usuarios/"
OTRA_CLAVE = "Otra-Clave#Planta26"


def sesion_real(username, password=CLAVE_VALIDA):
    """Inicia sesión por la API como lo haría el navegador."""
    cliente = APIClient()
    respuesta = cliente.post("/api/v1/auth/inicio-sesion/", {"username": username, "password": password}, format="json")
    assert respuesta.status_code == 200
    return cliente


def test_cambiar_el_rol_queda_en_la_bitacora_con_el_antes_y_el_despues(cliente_de, admin, usuarios):
    operador = usuarios[CodigoRol.OPERADOR]
    respuesta = cliente_de(admin).patch(f"{USUARIOS}{operador.pk}/", {"rol": "SUPERVISOR"}, format="json")
    assert respuesta.status_code == 200
    operador.refresh_from_db()
    assert operador.rol.codigo == CodigoRol.SUPERVISOR
    entrada = RegistroAuditoria.objects.get(accion=Accion.CAMBIO_ROL, id_entidad=str(operador.pk))
    assert entrada.valor_anterior["rol"] == CodigoRol.OPERADOR
    assert entrada.valor_nuevo["rol"] == CodigoRol.SUPERVISOR
    assert entrada.usuario == admin


def test_cambiar_solo_el_nombre_se_registra_como_modificacion(cliente_de, admin, usuarios):
    operador = usuarios[CodigoRol.OPERADOR]
    respuesta = cliente_de(admin).patch(f"{USUARIOS}{operador.pk}/", {"nombre": "  Juan Pérez  "}, format="json")
    assert respuesta.status_code == 200
    assert respuesta.data["nombre"] == "Juan Pérez"
    assert RegistroAuditoria.objects.filter(accion=Accion.MODIFICACION, id_entidad=str(operador.pk)).exists()


def test_guardar_sin_cambios_no_ensucia_la_bitacora(cliente_de, admin, usuarios):
    operador = usuarios[CodigoRol.OPERADOR]
    antes = RegistroAuditoria.objects.count()
    cliente_de(admin).patch(f"{USUARIOS}{operador.pk}/", {"nombre": operador.nombre, "rol": "OPERADOR"}, format="json")
    assert RegistroAuditoria.objects.count() == antes


def test_nadie_puede_cambiarse_su_propio_rol(cliente_de, admin):
    respuesta = cliente_de(admin).patch(f"{USUARIOS}{admin.pk}/", {"rol": "OPERADOR"}, format="json")
    assert respuesta.status_code == 400
    assert respuesta.data["detalle"] == "No puede cambiar su propio rol"
    admin.refresh_from_db()
    assert admin.rol.codigo == CodigoRol.ADMINISTRADOR


def test_el_nombre_no_puede_quedar_en_blanco(cliente_de, admin, usuarios):
    operador = usuarios[CodigoRol.OPERADOR]
    respuesta = cliente_de(admin).patch(f"{USUARIOS}{operador.pk}/", {"nombre": "   "}, format="json")
    assert respuesta.status_code == 400


def test_una_cuenta_desactivada_pierde_la_sesion_que_tenia_abierta(cliente_de, admin, usuarios):
    operador = usuarios[CodigoRol.OPERADOR]
    cliente_operador = sesion_real(operador.username)
    assert cliente_operador.get("/api/v1/auth/sesion/").status_code == 200

    cliente_de(admin).post(f"{USUARIOS}{operador.pk}/desactivar/")
    assert cliente_operador.get("/api/v1/auth/sesion/").status_code in {401, 403}


def test_reactivar_devuelve_el_acceso_y_queda_registrado(cliente_de, admin, usuarios):
    operador = usuarios[CodigoRol.OPERADOR]
    cliente = cliente_de(admin)
    cliente.post(f"{USUARIOS}{operador.pk}/desactivar/")
    respuesta = cliente.post(f"{USUARIOS}{operador.pk}/reactivar/")
    assert respuesta.status_code == 200
    operador.refresh_from_db()
    assert operador.is_active
    assert RegistroAuditoria.objects.filter(accion=Accion.REACTIVACION, id_entidad=str(operador.pk)).exists()
    sesion_real(operador.username)


def test_reactivar_una_cuenta_activa_no_hace_nada(cliente_de, admin, usuarios):
    operador = usuarios[CodigoRol.OPERADOR]
    antes = RegistroAuditoria.objects.count()
    assert cliente_de(admin).post(f"{USUARIOS}{operador.pk}/reactivar/").status_code == 200
    assert RegistroAuditoria.objects.count() == antes


def test_el_administrador_establece_una_clave_nueva_y_cierra_la_sesion_anterior(cliente_de, admin, usuarios):
    operador = usuarios[CodigoRol.OPERADOR]
    cliente_operador = sesion_real(operador.username)

    respuesta = cliente_de(admin).post(
        f"{USUARIOS}{operador.pk}/establecer-clave/",
        {"password": OTRA_CLAVE, "password_confirmacion": OTRA_CLAVE},
        format="json",
    )
    assert respuesta.status_code == 204
    assert cliente_operador.get("/api/v1/auth/sesion/").status_code in {401, 403}
    sesion_real(operador.username, OTRA_CLAVE)
    entrada = RegistroAuditoria.objects.get(accion=Accion.CAMBIO_CLAVE, id_entidad=str(operador.pk))
    assert OTRA_CLAVE not in str(entrada.valor_nuevo)


def test_la_clave_nueva_debe_confirmarse_y_cumplir_la_politica(cliente_de, admin, usuarios):
    url = f"{USUARIOS}{usuarios[CodigoRol.OPERADOR].pk}/establecer-clave/"
    cliente = cliente_de(admin)
    distinta = cliente.post(url, {"password": OTRA_CLAVE, "password_confirmacion": "otra"}, format="json")
    assert distinta.status_code == 400
    assert "password_confirmacion" in distinta.data["errores"]
    debil = cliente.post(url, {"password": "corta", "password_confirmacion": "corta"}, format="json")
    assert debil.status_code == 400
    assert "password" in debil.data["errores"]


def test_filtros_del_listado_de_usuarios(cliente_de, admin, usuarios):
    cliente = cliente_de(admin)
    cliente.post(f"{USUARIOS}{usuarios[CodigoRol.OPERADOR].pk}/desactivar/")

    def nombres(consulta):
        return {fila["username"] for fila in cliente.get(f"{USUARIOS}?{consulta}").data["resultados"]}

    assert nombres("buscar=supervisor") == {"supervisor.prueba"}
    assert nombres("rol=ADMINISTRADOR") == {"admin.prueba"}
    assert nombres("activo=false") == {"operador.prueba"}
    assert "operador.prueba" not in nombres("activo=true")
    assert nombres("activo=quizas") == {"operador.prueba", "supervisor.prueba", "admin.prueba"}


@pytest.mark.parametrize("rol", [CodigoRol.OPERADOR, CodigoRol.SUPERVISOR])
def test_solo_el_administrador_edita_cuentas(cliente_de, usuarios, rol):
    cliente = cliente_de(usuarios[rol])
    otro = usuarios[CodigoRol.ADMINISTRADOR]
    assert cliente.get(USUARIOS).status_code == 403
    assert cliente.patch(f"{USUARIOS}{otro.pk}/", {"nombre": "X"}, format="json").status_code == 403
    assert cliente.post(f"{USUARIOS}{otro.pk}/desactivar/").status_code == 403
