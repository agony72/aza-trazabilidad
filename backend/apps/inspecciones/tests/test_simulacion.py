"""El simulador reemplaza a la cámara en las demostraciones: tiene que comportarse como ella en los bordes."""

from datetime import UTC, datetime

from apps.inspecciones.simulacion import EstadoSimulador, payload

MOMENTO = datetime(2026, 11, 18, 10, 0, tzinfo=UTC)


def test_con_la_misma_semilla_el_simulador_repite_la_secuencia():
    primero = EstadoSimulador(centro=45, semiancho=40, semilla=7)
    segundo = EstadoSimulador(centro=45, semiancho=40, semilla=7)
    assert [primero.siguiente_angulo() for vuelta in range(50)] == [segundo.siguiente_angulo() for vuelta in range(50)]


def test_cerca_de_cero_grados_el_angulo_da_la_vuelta_y_nunca_sale_de_0_a_360():
    # Con el centro en 2° la deriva cruza el cero: el plato es circular y -3° debe quedar como 357°.
    estado = EstadoSimulador(centro=2, semiancho=10, semilla=3)
    angulos = [estado.siguiente_angulo() for vuelta in range(2000)]
    assert all(0 <= angulo < 360 for angulo in angulos)
    assert any(angulo > 300 for angulo in angulos)


def test_una_rafaga_sin_medicion_se_envia_sin_angulo_y_con_la_falla_de_la_camara(monkeypatch):
    estado = EstadoSimulador(centro=45, semiancho=40, semilla=1)
    monkeypatch.setattr(estado, "sin_medicion", lambda: True)
    datos = payload(estado, MOMENTO, "L-PRUEBA-001", "SAE 1008 5,5 mm")
    assert datos["angulo_salida"] is None
    assert (datos["confianza_angulo"], datos["confianza_salida"]) == ("SIN_CIRCULO", "NO DETECTADO")
    assert datos["metricas"]["exit_angle_deg"] is None


def test_cada_rafaga_simulada_usa_un_gatillo_nuevo():
    estado = EstadoSimulador(centro=45, semiancho=40, semilla=2)
    gatillos = [payload(estado, MOMENTO, "L-PRUEBA-001", "SAE 1008 5,5 mm")["numero_gatillo"] for vuelta in range(5)]
    assert gatillos == [1, 2, 3, 4, 5]
