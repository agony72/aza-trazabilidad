"""
Motor de reglas de alarma.

Se evalúa después de registrar cada inspección. Cada regla mira las últimas
N inspecciones de la misma receta y dispara un evento solo cuando la
condición recién se cumple, para no repetir el mismo aviso en cada batch.
"""

import logging

from django.utils import timezone

from apps.alarmas.models import Evento, ReglaAlarma, TipoRegla
from apps.inspecciones.dominio import Estado, distancia_angular
from apps.inspecciones.models import Inspeccion

log = logging.getLogger("aza.alarmas")


def ultimas(inspeccion: Inspeccion, cantidad: int) -> list[Inspeccion]:
    """Últimas `cantidad` inspecciones de la misma receta, de la más reciente a la más antigua."""
    receta_id = inspeccion.batch.lote.receta_id
    return list(
        Inspeccion.objects.filter(batch__lote__receta_id=receta_id, fecha_hora__lte=inspeccion.fecha_hora)
        .order_by("-fecha_hora", "-id")
        .only("id", "estado", "angulo_salida", "limite_min_aplicado", "limite_max_aplicado")[:cantidad]
    )


def racha_de(estado: str, ventana: list[Inspeccion], n: int) -> bool:
    """La racha llega exactamente a N: la inspección N+1 hacia atrás no la continúa."""
    if len(ventana) < n or any(i.estado != estado for i in ventana[:n]):
        return False
    return len(ventana) == n or ventana[n].estado != estado


def hay_deriva(ventana: list[Inspeccion], n: int) -> bool:
    """
    Deriva sostenida: en las últimas N inspecciones medidas y con límites, la
    distancia al centro de la tolerancia crece en cada batch, el ángulo se mueve
    siempre en la misma dirección y ya recorrió al menos la mitad del camino hacia
    el límite. Anticipa un rechazo antes de que ocurra; una oscilación cerca del
    centro no es una deriva.
    """
    # Un batch sin medición en medio de la deriva no la interrumpe: se miran los N últimos medidos.
    medidas = [i for i in ventana if i.limite_min_aplicado is not None and i.angulo_salida is not None][:n]
    if len(medidas) < n:
        return False
    cronologicas = list(reversed(medidas))
    ultima = cronologicas[-1]
    centro = (ultima.limite_min_aplicado + ultima.limite_max_aplicado) / 2
    semiancho = (ultima.limite_max_aplicado - ultima.limite_min_aplicado) / 2
    distancias = [distancia_angular(i.angulo_salida, centro) for i in cronologicas]
    # Lado del centro hacia el que se aleja, también sobre el plato circular.
    signos = {((i.angulo_salida - centro) % 360) < 180 for i in cronologicas}
    return (
        len(signos) == 1
        and all(b > a for a, b in zip(distancias, distancias[1:], strict=False))
        and distancias[-1] >= semiancho / 2
    )


def mensaje_de(regla: ReglaAlarma) -> str:
    textos = {
        TipoRegla.RECHAZOS_CONSECUTIVOS: f"{regla.parametro} inspecciones rechazadas consecutivas",
        TipoRegla.DERIVA_SOSTENIDA: (
            f"El ángulo se aleja del centro de la tolerancia en {regla.parametro} batches seguidos"
        ),
        TipoRegla.NO_CONCLUYENTES_CONSECUTIVOS: (
            f"{regla.parametro} inspecciones no concluyentes consecutivas: revisar la cámara"
        ),
    }
    return textos[regla.tipo]


def evaluar(inspeccion: Inspeccion) -> list[Evento]:
    reglas = list(ReglaAlarma.objects.filter(activa=True))
    if not reglas:
        return []
    # Ventana holgada: la deriva salta los batches sin medición.
    ventana = ultimas(inspeccion, 2 * max(r.parametro for r in reglas) + 2)

    eventos = []
    for regla in reglas:
        n = regla.parametro
        if regla.tipo == TipoRegla.RECHAZOS_CONSECUTIVOS:
            cumple = racha_de(Estado.RECHAZADO, ventana, n)
        elif regla.tipo == TipoRegla.NO_CONCLUYENTES_CONSECUTIVOS:
            cumple = racha_de(Estado.NO_CONCLUYENTE, ventana, n)
        elif regla.tipo == TipoRegla.DERIVA_SOSTENIDA:
            # Solo cuando la deriva comienza; no en cada batch mientras sigue.
            cumple = hay_deriva(ventana, n) and not hay_deriva(ventana[1:], n)
        else:
            cumple = False
        if cumple:
            eventos.append(
                Evento.objects.create(
                    inspeccion=inspeccion,
                    regla=regla,
                    fecha_hora=inspeccion.fecha_hora,
                    severidad=regla.severidad,
                    mensaje=mensaje_de(regla),
                )
            )
            log.info("evento_alarma", extra={"regla": regla.nombre, "inspeccion": inspeccion.pk})
    return eventos


def atender(evento: Evento, usuario) -> Evento:
    if not evento.atendido:
        evento.atendido = True
        evento.atendido_por = usuario
        evento.atendido_en = timezone.now()
        evento.save(update_fields=["atendido", "atendido_por", "atendido_en"])
    return evento
