"""Reglas de negocio de lotes."""

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.auditoria.models import Accion
from apps.auditoria.servicios import registrar
from apps.core.excepciones import ErrorNegocio
from apps.produccion.models import Lote

MSG_CODIGO_REPETIDO = "Ya existe un lote con ese código"
MSG_RECETA_INACTIVA = "La receta seleccionada está desactivada"


@transaction.atomic
def crear_lote(*, codigo, receta, fecha_inicio=None, observacion="", autor, request=None) -> Lote:
    codigo = codigo.strip().upper()
    if Lote.objects.filter(codigo__iexact=codigo).exists():
        raise ErrorNegocio(MSG_CODIGO_REPETIDO, "codigo_repetido")
    if not receta.activa:
        raise ErrorNegocio(MSG_RECETA_INACTIVA, "receta_inactiva")
    lote = Lote(
        codigo=codigo,
        receta=receta,
        fecha_inicio=fecha_inicio or timezone.now(),
        observacion=observacion.strip(),
        creado_por=autor,
    )
    lote.full_clean()
    lote.save()
    registrar(
        Accion.ALTA,
        "lote",
        lote.pk,
        request=request,
        usuario=autor,
        despues={"codigo": lote.codigo, "receta": receta.nombre, "fecha_inicio": lote.fecha_inicio.isoformat()},
    )
    return lote


def lote_en_curso() -> Lote | None:
    """El lote abierto de la línea. Si por datos antiguos hubiera más de uno, rige el más reciente."""
    return (
        Lote.objects.select_related("receta")
        .filter(fecha_termino__isnull=True)
        .order_by("-fecha_inicio", "-id")
        .first()
    )


def lote_en_el_momento(momento) -> Lote | None:
    """
    Lote que estaba en curso en `momento`. Así un resultado que llega atrasado,
    por ejemplo después de un corte de red, queda en el lote en que se midió.
    """
    return (
        Lote.objects.select_related("receta", "creado_por")
        .filter(fecha_inicio__lte=momento)
        .filter(Q(fecha_termino__isnull=True) | Q(fecha_termino__gte=momento))
        .order_by("-fecha_inicio", "-id")
        .first()
    )


def siguiente_codigo(momento=None) -> str:
    """Código correlativo del mes: L-AAMM-NNN."""
    prefijo = f"L-{timezone.localtime(momento or timezone.now()):%y%m}-"
    numeros = [
        int(codigo.removeprefix(prefijo))
        for codigo in Lote.objects.filter(codigo__startswith=prefijo).values_list("codigo", flat=True)
        if codigo.removeprefix(prefijo).isdigit()
    ]
    return f"{prefijo}{max(numeros, default=0) + 1:03d}"


@transaction.atomic
def iniciar_lote(*, receta, codigo="", observacion="", autor, request=None) -> Lote:
    """
    Cambio de orden de producción: cierra el lote en curso y abre el nuevo en el
    mismo instante. La línea tiene un solo lote abierto a la vez.
    """
    # Al segundo, como las marcas de la cámara: un resultado de ese mismo segundo ya es del lote nuevo.
    ahora = timezone.now().replace(microsecond=0)
    for abierto in Lote.objects.select_for_update().filter(fecha_termino__isnull=True):
        cerrar_lote(lote=abierto, autor=autor, request=request, fecha_termino=max(ahora, abierto.fecha_inicio))
    return crear_lote(
        codigo=codigo.strip() or siguiente_codigo(ahora),
        receta=receta,
        fecha_inicio=ahora,
        observacion=observacion,
        autor=autor,
        request=request,
    )


@transaction.atomic
def cerrar_lote(*, lote: Lote, autor, request=None, fecha_termino=None) -> Lote:
    if lote.fecha_termino is not None:
        raise ErrorNegocio("El lote ya está cerrado", "lote_cerrado")
    lote.fecha_termino = fecha_termino or timezone.now()
    if lote.fecha_termino < lote.fecha_inicio:
        raise ErrorNegocio("La fecha de término no puede ser anterior a la de inicio", "fechas_incoherentes")
    lote.save(update_fields=["fecha_termino"])
    registrar(
        Accion.MODIFICACION,
        "lote",
        lote.pk,
        request=request,
        usuario=autor,
        antes={"fecha_termino": None},
        despues={"fecha_termino": lote.fecha_termino.isoformat()},
        detalle="Cierre de lote",
    )
    return lote
