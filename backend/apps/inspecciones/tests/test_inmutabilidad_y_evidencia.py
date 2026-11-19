"""Inmutabilidad del registro y evidencia visual."""

import io
from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image

from apps.core.inmutable import RegistroInmutableError
from apps.inspecciones import retencion
from apps.inspecciones.models import Inspeccion

pytestmark = pytest.mark.django_db


def png_de_prueba(ancho=64, alto=48) -> bytes:
    salida = io.BytesIO()
    Image.new("RGB", (ancho, alto), (200, 80, 20)).save(salida, format="PNG")
    return salida.getvalue()


def subir(cliente_planta, inspeccion_id, contenido, nombre="resultado.png", tipo="image/png"):
    archivo = SimpleUploadedFile(nombre, contenido, content_type=tipo)
    return cliente_planta.post(
        f"/api/v1/ingesta/inspecciones/{inspeccion_id}/evidencia/", {"imagen": archivo}, format="multipart"
    )


def test_una_inspeccion_no_se_puede_editar_ni_borrar(ingresar):
    inspeccion = Inspeccion.objects.get(pk=ingresar().data["id"])
    inspeccion.estado = "RECHAZADO"
    with pytest.raises(RegistroInmutableError):
        inspeccion.save()
    with pytest.raises(RegistroInmutableError):
        inspeccion.delete()
    with pytest.raises(RegistroInmutableError):
        Inspeccion.objects.filter(pk=inspeccion.pk).update(estado="RECHAZADO")
    with pytest.raises(RegistroInmutableError):
        Inspeccion.objects.all().delete()
    inspeccion.refresh_from_db()
    assert inspeccion.estado == "APROBADO"


def test_no_existe_ruta_para_modificar_o_borrar_inspecciones(ingresar, cliente_de, admin):
    inspeccion_id = ingresar().data["id"]
    cliente = cliente_de(admin)
    for metodo in ("put", "patch", "delete"):
        respuesta = getattr(cliente, metodo)(f"/api/v1/inspecciones/{inspeccion_id}/", {"estado": "RECHAZADO"})
        assert respuesta.status_code == 405


def test_evidencia_valida_se_guarda_normalizada(cliente_planta, ingresar):
    inspeccion_id = ingresar().data["id"]
    respuesta = subir(cliente_planta, inspeccion_id, png_de_prueba(), nombre="../../etc/passwd.png")
    assert respuesta.status_code == 201
    ruta = Inspeccion.objects.get(pk=inspeccion_id).uri_evidencia
    assert ".." not in ruta and "passwd" not in ruta  # el nombre lo decide el servidor
    assert ruta.endswith(".png")


def test_archivo_que_finge_ser_imagen_se_rechaza(cliente_planta, ingresar):
    inspeccion_id = ingresar().data["id"]
    respuesta = subir(cliente_planta, inspeccion_id, b"<script>alert(1)</script>", nombre="falsa.png")
    assert respuesta.status_code == 400
    assert respuesta.data["detalle"] == "La evidencia debe ser una imagen PNG, JPEG o BMP válida"
    assert Inspeccion.objects.get(pk=inspeccion_id).uri_evidencia is None


def test_la_evidencia_se_registra_una_sola_vez(cliente_planta, ingresar):
    inspeccion_id = ingresar().data["id"]
    assert subir(cliente_planta, inspeccion_id, png_de_prueba()).status_code == 201
    segunda = subir(cliente_planta, inspeccion_id, png_de_prueba())
    assert segunda.status_code == 409


def test_retencion_borra_la_imagen_pero_conserva_el_registro(cliente_planta, ingresar, cliente_de, admin):
    antigua = (timezone.localtime() - timedelta(days=200)).replace(microsecond=0).isoformat()
    inspeccion_id = ingresar(fecha_hora=antigua).data["id"]
    subir(cliente_planta, inspeccion_id, png_de_prueba())

    resumen = retencion.aplicar()

    assert resumen.evidencias_eliminadas == 1
    inspeccion = Inspeccion.objects.get(pk=inspeccion_id)
    assert inspeccion.evidencia_eliminada_en is not None
    assert inspeccion.angulo_salida is not None  # el dato de proceso sigue intacto
    respuesta = cliente_de(admin).get(f"/api/v1/inspecciones/{inspeccion_id}/imagen/")
    assert respuesta.status_code == 410
    assert respuesta.data["detalle"].startswith(
        "Evidencia visual no disponible: eliminada por política de retención el "
    )


def test_retencion_desvincula_al_operador_vencido(ingresar, usuarios):
    from apps.core.roles import CodigoRol

    operador = usuarios[CodigoRol.OPERADOR]
    muy_antigua = (timezone.localtime() - timedelta(days=400)).replace(microsecond=0).isoformat()
    inspeccion_id = ingresar(fecha_hora=muy_antigua, operador=operador.username).data["id"]
    assert Inspeccion.objects.get(pk=inspeccion_id).operador == operador

    retencion.aplicar()

    assert Inspeccion.objects.get(pk=inspeccion_id).operador is None
