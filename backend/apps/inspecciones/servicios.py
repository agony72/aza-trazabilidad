"""
Registro de un resultado de inspección.

Secuencia:
1. Si la combinación gatillo + fecha ya existe, se devuelve el registro existente (reenvío).
2. Se valida el lote informado o, si no viene, se toma el que estaba en curso a esa hora.
   El operador es el que informa el agente o, si no lo informa, quien inició ese lote.
3. Se obtiene la versión de receta vigente en el momento de la medición.
4. Se determina el estado con la regla pura del dominio.
5. Se guardan batch e inspección en una sola transacción, copiando los límites.
6. Se avisa que hay una inspección nueva; las alarmas evalúan sus reglas.
"""

import logging
from dataclasses import dataclass

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.captura.models import EquipoCaptura
from apps.core.excepciones import ErrorNegocio
from apps.core.turnos import turno_de
from apps.inspecciones.dominio import determinar_estado
from apps.inspecciones.models import Inspeccion
from apps.inspecciones.senales import inspeccion_registrada
from apps.produccion.models import Batch, Lote
from apps.produccion.servicios import lote_en_el_momento
from apps.recetas.servicios import version_vigente

log = logging.getLogger("aza.ingesta")

MSG_LOTE_NO_REGISTRADO = "El lote indicado no está registrado"
MSG_RECETA_NO_CORRESPONDE = "La receta informada no corresponde a la receta del lote"
MSG_LOTE_CERRADO = "El lote ya estaba cerrado a la hora de la inspección"
MSG_SIN_LOTE_EN_CURSO = "No había un lote en curso a la hora de la inspección"


@dataclass(frozen=True)
class ResultadoIngesta:
    inspeccion: Inspeccion
    reenvio: bool


def inspeccion_existente(numero_gatillo: int, fecha_hora) -> Inspeccion | None:
    return (
        Inspeccion.objects.select_related("batch")
        .filter(batch__numero_gatillo=numero_gatillo, batch__fecha_hora_gatillo=fecha_hora)
        .first()
    )


def operador_de(username: str | None):
    if not username:
        return None
    return get_user_model().objects.filter(username=username.strip().lower(), is_active=True).first()


def operador_a_cargo(datos: dict, lote: Lote):
    """
    El operador que informa el agente, si lo informa. Si no, quien inició el lote en curso
    desde la pantalla de planta, que es la persona que estaba en la línea en ese momento.
    """
    informado = operador_de(datos.get("operador"))
    if informado is not None:
        return informado
    responsable = lote.creado_por
    return responsable if responsable is not None and responsable.is_active else None


def registrar_resultado(datos: dict, equipo: EquipoCaptura | None = None) -> ResultadoIngesta:
    numero_gatillo = datos["numero_gatillo"]
    fecha_hora = datos["fecha_hora"]

    existente = inspeccion_existente(numero_gatillo, fecha_hora)
    if existente is not None:
        log.info("ingesta_reenvio", extra={"inspeccion": existente.pk, "gatillo": numero_gatillo})
        return ResultadoIngesta(existente, reenvio=True)

    codigo_lote = (datos.get("codigo_lote") or "").strip()
    if codigo_lote:
        lote = Lote.objects.select_related("receta", "creado_por").filter(codigo__iexact=codigo_lote).first()
        if lote is None:
            raise ErrorNegocio(MSG_LOTE_NO_REGISTRADO, "lote_no_registrado")
    else:
        lote = lote_en_el_momento(fecha_hora)
        if lote is None:
            raise ErrorNegocio(MSG_SIN_LOTE_EN_CURSO, "sin_lote_en_curso")
    if lote.fecha_termino is not None and fecha_hora > lote.fecha_termino:
        # Un lote cerrado no cambia: su expediente es el que se entregó.
        raise ErrorNegocio(MSG_LOTE_CERRADO, "lote_cerrado")
    receta_informada = (datos.get("receta") or "").strip()
    if receta_informada and receta_informada.lower() != lote.receta.nombre.lower():
        raise ErrorNegocio(MSG_RECETA_NO_CORRESPONDE, "receta_no_corresponde")

    version = version_vigente(lote.receta, fecha_hora)
    limite_min = version.limite_min if version else None
    limite_max = version.limite_max if version else None
    estado = determinar_estado(
        datos["angulo_salida"],
        limite_min,
        limite_max,
        datos.get("confianza_angulo") or None,
        datos.get("confianza_salida") or None,
    )

    try:
        with transaction.atomic():
            batch = Batch.objects.create(
                lote=lote,
                numero_gatillo=numero_gatillo,
                fecha_hora_gatillo=fecha_hora,
                turno=turno_de(fecha_hora),
            )
            inspeccion = Inspeccion.objects.create(
                batch=batch,
                version_receta=version,
                operador=operador_a_cargo(datos, lote),
                equipo=equipo,
                fecha_hora=fecha_hora,
                angulo_salida=datos["angulo_salida"],
                confianza_angulo=datos.get("confianza_angulo") or "",
                confianza_salida=datos.get("confianza_salida") or "",
                limite_min_aplicado=limite_min,
                limite_max_aplicado=limite_max,
                estado=estado,
                total_frames=datos.get("total_frames"),
                frame_angulo=datos.get("frame_angulo"),
                metricas=datos.get("metricas") or {},
            )
            inspeccion_registrada.send(sender=Inspeccion, inspeccion=inspeccion)
    except IntegrityError:
        # Dos envíos simultáneos del mismo gatillo: gana uno, el otro es reenvío.
        existente = inspeccion_existente(numero_gatillo, fecha_hora)
        if existente is None:
            raise
        return ResultadoIngesta(existente, reenvio=True)

    if equipo is not None:
        EquipoCaptura.objects.filter(pk=equipo.pk).update(ultimo_resultado=timezone.now())
    log.info("ingesta_registrada", extra={"inspeccion": inspeccion.pk, "estado": estado})
    return ResultadoIngesta(inspeccion, reenvio=False)
