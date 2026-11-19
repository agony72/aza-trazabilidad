"""Motor de alarmas: deriva sostenida, rachas y permisos para atender."""

import pytest

from apps.alarmas.models import Evento, ReglaAlarma, TipoRegla
from apps.core.roles import CodigoRol

pytestmark = pytest.mark.django_db


def eventos_de_tipo(tipo):
    return Evento.objects.filter(regla__tipo=tipo).count()


def test_la_deriva_hacia_un_limite_avisa_una_sola_vez(ingresar):
    # Tolerancia 170° a 190°: centro 180°, mitad del camino al límite = 5°.
    for angulo in ("181", "182", "183", "184", "186"):
        ingresar(angulo_salida=angulo)
    assert eventos_de_tipo(TipoRegla.DERIVA_SOSTENIDA) == 1

    ingresar(angulo_salida="187")  # la misma deriva continúa: no se repite el aviso
    assert eventos_de_tipo(TipoRegla.DERIVA_SOSTENIDA) == 1


def test_una_oscilacion_cerca_del_centro_no_es_deriva(ingresar):
    for angulo in ("180.2", "180.4", "180.6", "180.8", "181.0"):
        ingresar(angulo_salida=angulo)
    assert eventos_de_tipo(TipoRegla.DERIVA_SOSTENIDA) == 0


def test_un_batch_sin_medicion_no_rompe_el_calculo_de_deriva(ingresar):
    for angulo in ("181", "182", None, "183", "184", "186"):
        assert ingresar(angulo_salida=angulo).status_code == 201
    assert eventos_de_tipo(TipoRegla.DERIVA_SOSTENIDA) == 1


def test_el_aviso_de_planta_sigue_a_la_regla_configurada(cliente_de, usuarios, ingresar):
    regla = ReglaAlarma.objects.get(tipo=TipoRegla.RECHAZOS_CONSECUTIVOS)
    regla.parametro = 4
    regla.save()
    operador = cliente_de(usuarios[CodigoRol.OPERADOR])
    for vuelta in range(3):
        ingresar(angulo_salida="200")
    vigente = operador.get("/api/v1/monitoreo/vigente/").data
    assert (vigente["umbral_rechazos"], vigente["alerta_rechazos"]) == (4, False)

    regla.activa = False
    regla.save()
    for vuelta in range(2):
        ingresar(angulo_salida="200")
    vigente = operador.get("/api/v1/monitoreo/vigente/").data
    assert (vigente["umbral_rechazos"], vigente["alerta_rechazos"]) == (None, False)


def test_solo_supervisor_y_administrador_atienden_alarmas(cliente_de, usuarios, ingresar):
    for vuelta in range(3):
        ingresar(angulo_salida="200")
    evento = Evento.objects.get(regla__tipo=TipoRegla.RECHAZOS_CONSECUTIVOS)
    url = f"/api/v1/alarmas/eventos/{evento.pk}/atender/"

    assert cliente_de(usuarios[CodigoRol.OPERADOR]).post(url).status_code == 403
    respuesta = cliente_de(usuarios[CodigoRol.SUPERVISOR]).post(url)
    assert respuesta.status_code == 200
    assert respuesta.data["atendido"] is True
