"""
Lecturas agregadas para la vista de planta y el panel de indicadores.

Los indicadores se agregan por turno, receta o día, nunca por persona:
ninguna consulta de este módulo agrupa por operador.
"""

from datetime import timedelta

from django.conf import settings
from django.db.models import Avg, Count, ExpressionWrapper, F, FloatField, Q, Value
from django.db.models.functions import Abs, Least, TruncDate
from django.utils import timezone

from apps.alarmas.models import Evento, ReglaAlarma, TipoRegla
from apps.captura.models import EquipoCaptura
from apps.core.turnos import inicio_del_turno, turno_de
from apps.inspecciones.dominio import ESTADOS_COMPUTABLES, Estado
from apps.inspecciones.models import Inspeccion
from apps.produccion.models import Lote
from apps.produccion.servicios import lote_en_curso
from apps.recetas.servicios import version_vigente

MSG_SIN_INSPECCIONES = "Aún no hay inspecciones registradas para esta receta"
MSG_DATOS_INSUFICIENTES = "Datos insuficientes para el período seleccionado"

# Distancia angular entre el ángulo y el centro de la tolerancia aplicada. El plato
# es circular: 355° está a 50° de un centro de 45°, no a 310°.
_DIFERENCIA = Abs(F("angulo_salida") - (F("limite_min_aplicado") + F("limite_max_aplicado")) / 2)
_DESVIACION = ExpressionWrapper(Least(_DIFERENCIA, Value(360) - _DIFERENCIA), output_field=FloatField())


def _redondear(valor, decimales=2):
    return None if valor is None else round(float(valor), decimales)


def _estado_equipos() -> list[dict]:
    limite = timezone.now() - timedelta(minutes=settings.AZA["EQUIPO_MINUTOS_SIN_CONTACTO"])
    alerta_cola = settings.AZA["COLA_PORCENTAJE_ALERTA"]
    equipos = []
    for equipo in EquipoCaptura.objects.filter(activo=True).order_by("nombre"):
        porcentaje = equipo.porcentaje_cola
        equipos.append(
            {
                "id": equipo.pk,
                "nombre": equipo.nombre,
                "ultimo_contacto": equipo.ultimo_contacto,
                "ultimo_resultado": equipo.ultimo_resultado,
                "sin_contacto": equipo.ultimo_contacto is None or equipo.ultimo_contacto < limite,
                "pendientes_envio": equipo.pendientes_envio,
                "capacidad_cola": equipo.capacidad_cola,
                "porcentaje_cola": porcentaje,
                "alerta_cola": porcentaje is not None and porcentaje >= alerta_cola,
                "version_agente": equipo.version_agente,
            }
        )
    return equipos


def estado_equipos() -> list[dict]:
    return _estado_equipos()


def _receta_activa():
    lote = Lote.objects.select_related("receta").filter(fecha_termino__isnull=True).order_by("-fecha_inicio").first()
    if lote is not None:
        return lote.receta, lote
    ultima = Inspeccion.objects.select_related("batch__lote__receta").order_by("-fecha_hora", "-id").first()
    if ultima is not None:
        return ultima.batch.lote.receta, ultima.batch.lote
    return None, None


def _fila(inspeccion: Inspeccion) -> dict:
    return {
        "id": inspeccion.pk,
        "fecha_hora": inspeccion.fecha_hora,
        "numero_gatillo": inspeccion.batch.numero_gatillo,
        "lote": inspeccion.batch.lote.codigo,
        "receta": inspeccion.batch.lote.receta.nombre,
        "angulo_salida": _redondear(inspeccion.angulo_salida),
        "limite_min_aplicado": _redondear(inspeccion.limite_min_aplicado),
        "limite_max_aplicado": _redondear(inspeccion.limite_max_aplicado),
        "estado": inspeccion.estado,
        "estado_texto": inspeccion.get_estado_display(),
    }


def resultados_del_turno(cantidad: int = 60) -> dict:
    """Lo medido desde que empezó el turno actual: conteo por estado y los últimos resultados."""
    ahora = timezone.now()
    desde = inicio_del_turno(ahora)
    del_turno = Inspeccion.objects.filter(fecha_hora__gte=desde)
    conteo = del_turno.aggregate(
        total=Count("id"),
        aprobados=Count("id", filter=Q(estado=Estado.APROBADO)),
        rechazados=Count("id", filter=Q(estado=Estado.RECHAZADO)),
        no_concluyentes=Count("id", filter=Q(estado=Estado.NO_CONCLUYENTE)),
        sin_receta=Count("id", filter=Q(estado=Estado.SIN_RECETA)),
    )
    recientes = del_turno.select_related("batch__lote__receta").order_by("-fecha_hora", "-id")[:cantidad]
    return {"turno": turno_de(ahora), "desde": desde, **conteo, "resultados": [_fila(i) for i in recientes]}


def resultado_vigente() -> dict:
    """Último resultado, tendencia de los últimos N batches y alertas."""
    receta, lote = _receta_activa()
    cantidad = settings.AZA["TENDENCIA_CANTIDAD"]
    # El aviso de la pantalla de planta sigue a la regla de alarma configurada por
    # el administrador: si la regla cambia de umbral o se suspende, el aviso también.
    regla = ReglaAlarma.objects.filter(tipo=TipoRegla.RECHAZOS_CONSECUTIVOS, activa=True).order_by("parametro").first()
    umbral = regla.parametro if regla else None

    abierto = lote_en_curso()
    respuesta = {
        "hora_servidor": timezone.now(),
        "receta": None,
        "lote": lote.codigo if lote else None,
        # Nulo cuando nadie ha iniciado un lote: la planta no tiene a qué asociar sus resultados.
        "lote_en_curso": (
            {
                "id": abierto.pk,
                "codigo": abierto.codigo,
                "receta": abierto.receta.nombre,
                "receta_id": abierto.receta_id,
                "fecha_inicio": abierto.fecha_inicio,
            }
            if abierto
            else None
        ),
        "bandas": None,
        "ultimo": None,
        "tendencia": [],
        "cantidad_tendencia": 0,
        "mensaje": MSG_SIN_INSPECCIONES,
        "rechazos_consecutivos": 0,
        "alerta_rechazos": False,
        "umbral_rechazos": umbral,
        "eventos_activos": [],
        "equipos": _estado_equipos(),
    }
    if receta is None:
        return respuesta

    vigente = version_vigente(receta)
    respuesta["receta"] = receta.nombre
    respuesta["bandas"] = (
        {
            "version": vigente.numero_version,
            "limite_min": _redondear(vigente.limite_min),
            "limite_max": _redondear(vigente.limite_max),
        }
        if vigente
        else None
    )

    recientes = list(
        Inspeccion.objects.filter(batch__lote__receta=receta)
        .select_related("batch__lote__receta")
        .order_by("-fecha_hora", "-id")[:cantidad]
    )
    if recientes:
        respuesta["mensaje"] = None
        respuesta["ultimo"] = _fila(recientes[0])
        respuesta["tendencia"] = [_fila(i) for i in reversed(recientes)]
        respuesta["cantidad_tendencia"] = len(recientes)
        racha = 0
        for inspeccion in recientes:
            if inspeccion.estado != Estado.RECHAZADO:
                break
            racha += 1
        respuesta["rechazos_consecutivos"] = racha
        # La alerta permanece hasta que un resultado posterior sea aprobado.
        respuesta["alerta_rechazos"] = umbral is not None and racha >= umbral

    respuesta["eventos_activos"] = [
        {"id": e.pk, "fecha_hora": e.fecha_hora, "severidad": e.severidad, "mensaje": e.mensaje}
        for e in Evento.objects.filter(atendido=False).order_by("-fecha_hora")[:5]
    ]
    return respuesta


def indicadores(desde, hasta, receta_id=None, turno=None) -> dict:
    """Tasa de aprobación, desviación media y volumen por turno y receta."""
    minimo = settings.AZA["MINIMO_REGISTROS_INDICADOR"]
    base = Inspeccion.objects.filter(fecha_hora__gte=desde, fecha_hora__lt=hasta)
    if receta_id:
        base = base.filter(batch__lote__receta_id=receta_id)
    if turno:
        base = base.filter(batch__turno=turno)

    conteo = base.aggregate(
        total=Count("id"),
        aprobadas=Count("id", filter=Q(estado=Estado.APROBADO)),
        rechazadas=Count("id", filter=Q(estado=Estado.RECHAZADO)),
        sin_receta=Count("id", filter=Q(estado=Estado.SIN_RECETA)),
        no_concluyentes=Count("id", filter=Q(estado=Estado.NO_CONCLUYENTE)),
    )
    computables = conteo["aprobadas"] + conteo["rechazadas"]
    desviacion = base.filter(estado__in=ESTADOS_COMPUTABLES).aggregate(media=Avg(_DESVIACION))["media"]

    def tasa(aprobadas, total):
        return _redondear(100 * aprobadas / total, 1) if total >= minimo else None

    por_receta = []
    for fila in (
        base.values("batch__lote__receta_id", "batch__lote__receta__nombre")
        .annotate(
            total=Count("id"),
            aprobadas=Count("id", filter=Q(estado=Estado.APROBADO)),
            rechazadas=Count("id", filter=Q(estado=Estado.RECHAZADO)),
            desviacion=Avg(_DESVIACION, filter=Q(estado__in=ESTADOS_COMPUTABLES)),
        )
        .order_by("batch__lote__receta__nombre")
    ):
        n = fila["aprobadas"] + fila["rechazadas"]
        por_receta.append(
            {
                "receta_id": fila["batch__lote__receta_id"],
                "receta": fila["batch__lote__receta__nombre"],
                "total": fila["total"],
                "computables": n,
                "tasa_aprobacion": tasa(fila["aprobadas"], n),
                "desviacion_media": _redondear(fila["desviacion"]) if n >= minimo else None,
            }
        )

    por_turno = [
        {"turno": fila["batch__turno"], "total": fila["total"], "rechazadas": fila["rechazadas"]}
        for fila in base.values("batch__turno")
        .annotate(total=Count("id"), rechazadas=Count("id", filter=Q(estado=Estado.RECHAZADO)))
        .order_by("batch__turno")
    ]
    turno_receta = [
        {"turno": f["batch__turno"], "receta": f["batch__lote__receta__nombre"], "total": f["total"]}
        for f in base.values("batch__turno", "batch__lote__receta__nombre")
        .annotate(total=Count("id"))
        .order_by("batch__turno", "batch__lote__receta__nombre")
    ]

    serie = []
    for fila in (
        base.annotate(dia=TruncDate("fecha_hora", tzinfo=timezone.get_current_timezone()))
        .values("dia")
        .annotate(
            total=Count("id"),
            aprobadas=Count("id", filter=Q(estado=Estado.APROBADO)),
            rechazadas=Count("id", filter=Q(estado=Estado.RECHAZADO)),
            desviacion=Avg(_DESVIACION, filter=Q(estado__in=ESTADOS_COMPUTABLES)),
        )
        .order_by("dia")
    ):
        n = fila["aprobadas"] + fila["rechazadas"]
        serie.append(
            {
                "dia": fila["dia"],
                "total": fila["total"],
                "computables": n,
                "tasa_aprobacion": tasa(fila["aprobadas"], n),
                "desviacion_media": _redondear(fila["desviacion"]) if n >= minimo else None,
            }
        )

    suficientes = computables >= minimo
    return {
        "periodo": {"desde": desde, "hasta": hasta},
        "minimo_registros": minimo,
        "registros": conteo["total"],
        "computables": computables,
        "excluidas": {"sin_receta": conteo["sin_receta"], "no_concluyentes": conteo["no_concluyentes"]},
        "aprobadas": conteo["aprobadas"],
        "rechazadas": conteo["rechazadas"],
        "tasa_aprobacion": tasa(conteo["aprobadas"], computables),
        "desviacion_media": _redondear(desviacion) if suficientes else None,
        "mensaje": None if suficientes else MSG_DATOS_INSUFICIENTES,
        "por_receta": por_receta,
        "por_turno": por_turno,
        "por_turno_y_receta": turno_receta,
        "serie_diaria": serie,
    }
