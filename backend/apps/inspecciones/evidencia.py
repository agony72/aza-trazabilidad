"""
Imagen de evidencia de cada inspección (dato no estructurado).

La imagen se guarda fuera de la base, en una carpeta privada del servidor o, si se
configura, en un almacenamiento compatible con S3; la inspección solo guarda la ruta.
Toda imagen se valida y se vuelve a guardar como PNG, así se descartan archivos que no
son imágenes de verdad o que traen contenido escondido.
"""

import io
import uuid
import warnings

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import storages
from django.utils import timezone
from PIL import Image, UnidentifiedImageError

from apps.core.excepciones import ErrorNegocio
from apps.inspecciones.models import Inspeccion

FORMATOS_ACEPTADOS = {"PNG", "JPEG", "BMP"}
PIXELES_MAXIMOS = 40_000_000

MSG_ARCHIVO_INVALIDO = "La evidencia debe ser una imagen PNG, JPEG o BMP válida"
MSG_DEMASIADO_GRANDE = "La imagen supera el tamaño máximo permitido"
MSG_YA_TIENE_EVIDENCIA = "La inspección ya tiene evidencia registrada"


def almacen():
    return storages["evidencia"]


def normalizar(archivo) -> bytes:
    if archivo.size > settings.EVIDENCIA_TAMANO_MAXIMO_BYTES:
        raise ErrorNegocio(MSG_DEMASIADO_GRANDE, "evidencia_grande", 413)
    contenido = archivo.read()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(contenido)) as imagen:
                if imagen.format not in FORMATOS_ACEPTADOS:
                    raise ErrorNegocio(MSG_ARCHIVO_INVALIDO, "evidencia_invalida")
                if imagen.width * imagen.height > PIXELES_MAXIMOS:
                    raise ErrorNegocio(MSG_DEMASIADO_GRANDE, "evidencia_grande", 413)
                imagen.verify()
            with Image.open(io.BytesIO(contenido)) as imagen:
                salida = io.BytesIO()
                imagen.convert("RGB").save(salida, format="PNG", optimize=True)
                return salida.getvalue()
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombWarning) as exc:
        raise ErrorNegocio(MSG_ARCHIVO_INVALIDO, "evidencia_invalida") from exc


def guardar_evidencia(inspeccion: Inspeccion, archivo) -> str:
    if inspeccion.uri_evidencia:
        raise ErrorNegocio(MSG_YA_TIENE_EVIDENCIA, "evidencia_existente", 409)
    png = normalizar(archivo)
    # El nombre lo decide el servidor: nunca se usa el nombre que envía el cliente.
    ruta = f"{inspeccion.fecha_hora:%Y/%m/%d}/insp-{inspeccion.pk}-{uuid.uuid4().hex}.png"
    guardada = almacen().save(ruta, ContentFile(png))
    sin_imagen = Inspeccion.objects.filter(pk=inspeccion.pk, uri_evidencia__isnull=True)
    actualizadas = sin_imagen.actualizar_columnas_permitidas(uri_evidencia=guardada)
    if actualizadas == 0:
        almacen().delete(guardada)
        raise ErrorNegocio(MSG_YA_TIENE_EVIDENCIA, "evidencia_existente", 409)
    return guardada


def abrir_evidencia(inspeccion: Inspeccion):
    return almacen().open(inspeccion.uri_evidencia, "rb")


def url_firmada(inspeccion: Inspeccion) -> str | None:
    """Con almacenamiento S3 devuelve un enlace firmado de 5 minutos; en disco local, None."""
    if settings.ALMACEN_EVIDENCIA != "s3":
        return None
    return almacen().url(inspeccion.uri_evidencia)


def eliminar_por_retencion(inspeccion: Inspeccion) -> None:
    if inspeccion.uri_evidencia and almacen().exists(inspeccion.uri_evidencia):
        almacen().delete(inspeccion.uri_evidencia)
    Inspeccion.objects.filter(pk=inspeccion.pk, evidencia_eliminada_en__isnull=True).actualizar_columnas_permitidas(
        evidencia_eliminada_en=timezone.now()
    )
