"""Vista de planta, indicadores y alarmas."""

import pytest

from apps.alarmas.models import Evento
from apps.core.roles import CodigoRol

pytestmark = pytest.mark.django_db


def test_vista_sin_inspecciones_muestra_el_mensaje_literal(cliente_de, usuarios, lote):
    respuesta = cliente_de(usuarios[CodigoRol.OPERADOR]).get("/api/v1/monitoreo/vigente/")
    assert respuesta.status_code == 200
    assert respuesta.data["ultimo"] is None
    assert respuesta.data["mensaje"] == "Aún no hay inspecciones registradas para esta receta"


def test_tres_rechazos_seguidos_activan_la_alerta_hasta_un_aprobado(cliente_de, usuarios, ingresar):
    operador = cliente_de(usuarios[CodigoRol.OPERADOR])
    for vuelta in range(3):
        ingresar(angulo_salida="200")
    vigente = operador.get("/api/v1/monitoreo/vigente/").data
    assert vigente["rechazos_consecutivos"] == 3
    assert vigente["alerta_rechazos"] is True
    assert vigente["bandas"] == {"version": 1, "limite_min": 170.0, "limite_max": 190.0}
    assert Evento.objects.filter(regla__tipo="RECHAZOS_CONSECUTIVOS").count() == 1

    ingresar(angulo_salida="200")  # la racha sigue: no se repite el evento
    assert Evento.objects.filter(regla__tipo="RECHAZOS_CONSECUTIVOS").count() == 1

    ingresar(angulo_salida="180")
    vigente = operador.get("/api/v1/monitoreo/vigente/").data
    assert vigente["alerta_rechazos"] is False
    assert vigente["ultimo"]["estado"] == "APROBADO"


def test_tendencia_limitada_a_veinte_en_orden_cronologico(cliente_de, usuarios, ingresar):
    for vuelta in range(23):
        ingresar(angulo_salida="180")
    datos = cliente_de(usuarios[CodigoRol.OPERADOR]).get("/api/v1/monitoreo/vigente/").data
    assert datos["cantidad_tendencia"] == 20
    fechas = [punto["fecha_hora"] for punto in datos["tendencia"]]
    assert fechas == sorted(fechas)


def test_indicadores_excluyen_sin_receta_y_no_concluyentes(cliente_de, usuarios, ingresar):
    for angulo in ["175", "180", "185", "189", "200"]:
        ingresar(angulo_salida=angulo)
    ingresar(angulo_salida="180", confianza_angulo="baja")
    respuesta = cliente_de(usuarios[CodigoRol.SUPERVISOR]).get("/api/v1/indicadores/")
    datos = respuesta.data
    assert respuesta.status_code == 200
    assert datos["registros"] == 6
    assert datos["computables"] == 5
    assert datos["excluidas"]["no_concluyentes"] == 1
    assert datos["tasa_aprobacion"] == 80.0
    # Desviación respecto del centro (180): 5, 0, 5, 9, 20 -> media 7,8
    assert datos["desviacion_media"] == pytest.approx(7.8)
    assert {"turno", "total", "rechazadas"} <= set(datos["por_turno"][0])


def test_indicadores_con_pocos_datos_no_informan_un_valor_enganoso(cliente_de, usuarios, ingresar):
    ingresar(angulo_salida="180")
    datos = cliente_de(usuarios[CodigoRol.SUPERVISOR]).get("/api/v1/indicadores/").data
    assert datos["tasa_aprobacion"] is None
    assert datos["mensaje"] == "Datos insuficientes para el período seleccionado"


def test_indicadores_nunca_se_agrupan_por_persona(cliente_de, usuarios, ingresar):
    for vuelta in range(6):
        ingresar(operador=usuarios[CodigoRol.OPERADOR].username)
    texto = str(cliente_de(usuarios[CodigoRol.SUPERVISOR]).get("/api/v1/indicadores/").data)
    assert "operador" not in texto.lower()


def test_la_desviacion_media_es_circular(cliente_de, usuarios, receta, ingresar):
    receta.versiones.update(limite_min=0, limite_max=90)
    for angulo in ["40", "50", "355", "100", "45"]:
        ingresar(angulo_salida=angulo)
    datos = cliente_de(usuarios[CodigoRol.SUPERVISOR]).get("/api/v1/indicadores/").data
    # Distancias al centro de 45°: 5, 5, 50, 55, 0 -> media 23
    assert datos["desviacion_media"] == pytest.approx(23.0)
