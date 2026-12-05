"""Tareas diarias: cuánto se espera y que la tarea corra una vez por día."""

from datetime import datetime, time
from zoneinfo import ZoneInfo

import pytest

from apps.core import programacion

SANTIAGO = ZoneInfo("America/Santiago")


def test_antes_de_la_hora_espera_lo_que_falta():
    ahora = datetime(2026, 12, 5, 1, 30, tzinfo=SANTIAGO)
    assert programacion.segundos_hasta(time(3, 0), ahora) == 90 * 60


def test_pasada_la_hora_espera_hasta_el_dia_siguiente():
    ahora = datetime(2026, 12, 5, 3, 0, tzinfo=SANTIAGO)
    assert programacion.segundos_hasta(time(3, 0), ahora) == 24 * 3600


def test_el_dia_del_cambio_de_horario_cuenta_las_horas_reales():
    # En Chile el horario de verano parte el primer domingo de septiembre: a las 00:00 del
    # sábado al domingo el reloj salta a la 01:00, así que esa noche dura una hora menos.
    ahora = datetime(2026, 9, 5, 22, 0, tzinfo=SANTIAGO)
    assert programacion.segundos_hasta(time(3, 0), ahora) == 4 * 3600


def test_leer_hora_rechaza_un_formato_que_no_sirve():
    assert programacion.leer_hora("02:00") == time(2, 0)
    with pytest.raises(ValueError, match="formato HH:MM"):
        programacion.leer_hora("2 de la mañana")


def test_repetir_cada_dia_espera_y_ejecuta_en_orden():
    eventos = []

    class Detener(Exception):
        pass

    def dormir(segundos):
        eventos.append(("espera", segundos))
        if len(eventos) > 3:
            raise Detener

    def ahora():
        return datetime(2026, 12, 5, 2, 0, tzinfo=SANTIAGO)

    with pytest.raises(Detener):
        programacion.repetir_cada_dia(time(3, 0), lambda: eventos.append(("tarea", None)), dormir, ahora)

    assert eventos[:3] == [("espera", 3600), ("tarea", None), ("espera", 3600)]


def test_si_la_tarea_falla_una_noche_se_intenta_al_dia_siguiente(caplog):
    intentos = []

    class Detener(Exception):
        pass

    def tarea():
        intentos.append(1)
        raise RuntimeError("pg_dump no respondió")

    def dormir(segundos):
        if len(intentos) >= 2:
            raise Detener

    with pytest.raises(Detener):
        programacion.repetir_cada_dia(time(2, 0), tarea, dormir, lambda: datetime(2026, 12, 5, 1, 0, tzinfo=SANTIAGO))

    assert len(intentos) == 2
    assert "tarea_diaria_fallida" in caplog.text
