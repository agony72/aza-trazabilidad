"""Reglas de negocio de lotes."""

from django.db import transaction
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
