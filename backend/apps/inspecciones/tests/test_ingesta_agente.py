"""Lo que el agente de planta consulta o informa además de los resultados: cola, receta y evidencia."""

import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from apps.captura import credenciales
from apps.captura.models import EquipoCaptura
from apps.inspecciones import evidencia
from apps.recetas.models import VersionReceta

pytestmark = pytest.mark.django_db
ESTADO = "/api/v1/ingesta/estado/"


def imagen_de_prueba(formato="PNG", ancho=32, alto=24) -> bytes:
    salida = io.BytesIO()
    Image.new("RGB", (ancho, alto), (30, 90, 160)).save(salida, format=formato)
    return salida.getvalue()


def subir(cliente, inspeccion_id, contenido=None, campo="imagen"):
    datos = {}
    if contenido is not None:
        datos[campo] = SimpleUploadedFile("resultado.bin", contenido, content_type="application/octet-stream")
    return cliente.post(f"/api/v1/ingesta/inspecciones/{inspeccion_id}/evidencia/", datos, format="multipart")


def test_el_agente_informa_su_cola_y_su_version(cliente_planta, equipo_y_clave):
    respuesta = cliente_planta.post(
        ESTADO, {"pendientes": 40, "capacidad": 200, "version_agente": "1.4.0"}, format="json"
    )
    assert respuesta.status_code == 204
    equipo = EquipoCaptura.objects.get(pk=equipo_y_clave[0].pk)
    assert (equipo.pendientes_envio, equipo.capacidad_cola, equipo.version_agente) == (40, 200, "1.4.0")
    assert equipo.porcentaje_cola == 20
    assert equipo.ultimo_contacto is not None


def test_si_el_agente_no_manda_capacidad_ni_version_se_conservan(cliente_planta, equipo_y_clave):
    cliente_planta.post(ESTADO, {"pendientes": 5, "capacidad": 100, "version_agente": "1.4.0"}, format="json")
    cliente_planta.post(ESTADO, {"pendientes": 7}, format="json")
    equipo = EquipoCaptura.objects.get(pk=equipo_y_clave[0].pk)
    assert (equipo.pendientes_envio, equipo.capacidad_cola, equipo.version_agente) == (7, 100, "1.4.0")


@pytest.mark.parametrize("cuerpo", [{}, {"pendientes": -1}, {"pendientes": 3, "capacidad": 0}])
def test_un_estado_mal_formado_se_rechaza(cliente_planta, cuerpo):
    assert cliente_planta.post(ESTADO, cuerpo, format="json").status_code == 400


def test_la_receta_vigente_del_lote_trae_sus_limites(cliente_planta, lote):
    respuesta = cliente_planta.get(f"/api/v1/ingesta/lotes/{lote.codigo.lower()}/receta-vigente/")
    assert respuesta.status_code == 200
    assert respuesta.data["lote"] == lote.codigo
    assert respuesta.data["receta"] == lote.receta.nombre
    assert respuesta.data["version"] == 1
    assert (respuesta.data["limite_min"], respuesta.data["limite_max"]) == (170, 190)


def test_un_lote_sin_version_vigente_devuelve_limites_vacios(cliente_planta, lote):
    VersionReceta.objects.filter(receta=lote.receta).delete()
    respuesta = cliente_planta.get(f"/api/v1/ingesta/lotes/{lote.codigo}/receta-vigente/")
    assert respuesta.status_code == 200
    assert respuesta.data["version"] is None
    assert respuesta.data["limite_min"] is None


def test_un_lote_desconocido_devuelve_404(cliente_planta, lote):
    respuesta = cliente_planta.get("/api/v1/ingesta/lotes/NO-EXISTE/receta-vigente/")
    assert respuesta.status_code == 404
    assert respuesta.data["detalle"] == "El lote indicado no está registrado"


def test_la_evidencia_jpeg_se_guarda_como_png(cliente_planta, ingresar):
    inspeccion_id = ingresar().data["id"]
    respuesta = subir(cliente_planta, inspeccion_id, imagen_de_prueba("JPEG"))
    assert respuesta.status_code == 201
    assert respuesta.data["evidencia"].endswith(".png")
    with evidencia.almacen().open(respuesta.data["evidencia"], "rb") as guardada:
        assert Image.open(guardada).format == "PNG"


def test_un_formato_no_aceptado_se_rechaza_aunque_sea_imagen(cliente_planta, ingresar):
    inspeccion_id = ingresar().data["id"]
    respuesta = subir(cliente_planta, inspeccion_id, imagen_de_prueba("GIF"))
    assert respuesta.status_code == 400
    assert respuesta.data["detalle"] == evidencia.MSG_ARCHIVO_INVALIDO


def test_una_imagen_que_supera_el_peso_maximo_se_rechaza(cliente_planta, ingresar, settings):
    settings.EVIDENCIA_TAMANO_MAXIMO_BYTES = 100
    inspeccion_id = ingresar().data["id"]
    respuesta = subir(cliente_planta, inspeccion_id, imagen_de_prueba(ancho=200, alto=200))
    assert respuesta.status_code == 413
    assert respuesta.data["detalle"] == evidencia.MSG_DEMASIADO_GRANDE


def test_una_imagen_con_demasiados_pixeles_se_rechaza(cliente_planta, ingresar, monkeypatch):
    monkeypatch.setattr(evidencia, "PIXELES_MAXIMOS", 100)
    inspeccion_id = ingresar().data["id"]
    respuesta = subir(cliente_planta, inspeccion_id, imagen_de_prueba(ancho=20, alto=20))
    assert respuesta.status_code == 413


def test_falta_el_campo_imagen(cliente_planta, ingresar):
    inspeccion_id = ingresar().data["id"]
    respuesta = subir(cliente_planta, inspeccion_id, imagen_de_prueba(), campo="foto")
    assert respuesta.status_code == 400
    assert respuesta.data["detalle"] == "Falta el campo obligatorio (imagen)"


def test_un_equipo_no_puede_adjuntar_evidencia_a_inspecciones_de_otro(ingresar):
    inspeccion_id = ingresar().data["id"]
    otro = EquipoCaptura.objects.create(nombre="Otro equipo")
    cliente_otro = APIClient()
    cliente_otro.credentials(HTTP_AUTHORIZATION=f"ClaveServicio {credenciales.emitir_clave(otro)}")
    respuesta = subir(cliente_otro, inspeccion_id, imagen_de_prueba())
    assert respuesta.status_code == 404
