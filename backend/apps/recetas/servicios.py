"""Reglas de negocio de recetas y versiones."""

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.auditoria.models import Accion
from apps.auditoria.servicios import registrar
from apps.core.excepciones import ErrorNegocio
from apps.recetas.models import ANGULO_MAX, ANGULO_MIN, Receta, VersionReceta

MSG_NOMBRE_REPETIDO = "Ya existe una receta con ese nombre"
MSG_MIN_MAYOR = "El límite mínimo debe ser menor que el máximo"
MSG_FUERA_RANGO = "Los límites deben estar entre 0 y 360 grados"
MSG_TIENE_INSPECCIONES = "Esta receta tiene inspecciones asociadas y solo puede desactivarse"


def validar_limites(limite_min: Decimal, limite_max: Decimal) -> None:
    if not (ANGULO_MIN <= limite_min <= ANGULO_MAX and ANGULO_MIN <= limite_max <= ANGULO_MAX):
        raise ErrorNegocio(MSG_FUERA_RANGO, "limites_fuera_rango")
    if limite_min >= limite_max:
        raise ErrorNegocio(MSG_MIN_MAYOR, "limites_incoherentes")


def version_a_dict(version: VersionReceta) -> dict:
    return {
        "numero_version": version.numero_version,
        "limite_min": str(version.limite_min),
        "limite_max": str(version.limite_max),
        "vigente_desde": version.vigente_desde.isoformat(),
    }


@transaction.atomic
def crear_receta(*, nombre, descripcion, limite_min, limite_max, autor, request=None, vigente_desde=None):
    nombre = nombre.strip()
    if Receta.objects.filter(nombre__iexact=nombre).exists():
        raise ErrorNegocio(MSG_NOMBRE_REPETIDO, "nombre_repetido")
    validar_limites(limite_min, limite_max)
    receta = Receta.objects.create(nombre=nombre, descripcion=descripcion.strip())
    version = VersionReceta.objects.create(
        receta=receta,
        numero_version=1,
        limite_min=limite_min,
        limite_max=limite_max,
        vigente_desde=vigente_desde or timezone.now(),
        autor=autor,
    )
    registrar(
        Accion.ALTA,
        "receta",
        receta.pk,
        request=request,
        usuario=autor,
        despues={"nombre": receta.nombre, "descripcion": receta.descripcion, **version_a_dict(version)},
    )
    return receta


def version_vigente(receta: Receta, momento=None) -> VersionReceta | None:
    momento = momento or timezone.now()
    return receta.versiones.vigentes_en(momento).order_by("-numero_version").first()


def inspecciones_evaluadas_con(version: VersionReceta) -> int:
    """Cuántas inspecciones se interpretaron con esta versión (se muestra antes de confirmar un cambio)."""
    return version.inspecciones.count()


@transaction.atomic
def crear_nueva_version(*, receta: Receta, limite_min, limite_max, autor, request=None) -> VersionReceta:
    """Cierra la versión vigente y abre una nueva en una sola transacción."""
    validar_limites(limite_min, limite_max)
    # Se bloquea la fila para que dos administradores no creen la misma versión al mismo tiempo.
    receta = Receta.objects.select_for_update().get(pk=receta.pk)
    if not receta.activa:
        raise ErrorNegocio("La receta está desactivada: reactívela antes de crear una versión.", "receta_inactiva")

    ahora = timezone.now()
    anterior = receta.versiones.select_for_update().filter(vigente_hasta__isnull=True).first()
    if anterior is not None:
        anterior.vigente_hasta = ahora
        anterior.save(update_fields=["vigente_hasta"])
    # El número sigue al último, aunque la versión anterior ya esté cerrada.
    ultimo_numero = receta.versiones.order_by("-numero_version").values_list("numero_version", flat=True).first() or 0

    nueva = VersionReceta.objects.create(
        receta=receta,
        numero_version=ultimo_numero + 1,
        limite_min=limite_min,
        limite_max=limite_max,
        vigente_desde=ahora,
        autor=autor,
    )
    registrar(
        Accion.NUEVA_VERSION,
        "receta",
        receta.pk,
        request=request,
        usuario=autor,
        antes=version_a_dict(anterior) if anterior else None,
        despues=version_a_dict(nueva),
    )
    return nueva


@transaction.atomic
def cambiar_estado_receta(*, receta: Receta, activa: bool, autor, request=None) -> Receta:
    # Si ya está en ese estado no se hace nada, así la bitácora no se llena de entradas repetidas.
    if receta.activa == activa:
        return receta
    receta.activa = activa
    receta.save(update_fields=["activa"])
    registrar(
        Accion.REACTIVACION if activa else Accion.DESACTIVACION,
        "receta",
        receta.pk,
        request=request,
        usuario=autor,
        antes={"activa": not activa},
        despues={"activa": activa},
    )
    return receta


@transaction.atomic
def actualizar_descripcion(*, receta: Receta, descripcion: str, autor, request=None) -> Receta:
    anterior = receta.descripcion
    if descripcion.strip() == anterior:
        return receta
    receta.descripcion = descripcion.strip()
    receta.save(update_fields=["descripcion"])
    registrar(
        Accion.MODIFICACION,
        "receta",
        receta.pk,
        request=request,
        usuario=autor,
        antes={"descripcion": anterior},
        despues={"descripcion": receta.descripcion},
    )
    return receta
