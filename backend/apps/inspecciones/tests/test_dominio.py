"""Pruebas unitarias de la regla del veredicto. Caja negra por partición y valores límite."""

from decimal import Decimal as D

import pytest

from apps.inspecciones.dominio import Estado, desviacion_del_centro, determinar_estado


@pytest.mark.parametrize(
    ("angulo", "esperado"),
    [
        (D("185"), Estado.APROBADO),  # dentro del rango
        (D("170"), Estado.APROBADO),  # límite mínimo, inclusive
        (D("190"), Estado.APROBADO),  # límite máximo, inclusive
        (D("169.99"), Estado.RECHAZADO),  # justo bajo el mínimo
        (D("190.01"), Estado.RECHAZADO),  # justo sobre el máximo
        (D("0"), Estado.RECHAZADO),
        (D("360"), Estado.RECHAZADO),
    ],
)
def test_veredicto_segun_tolerancia(angulo, esperado):
    assert determinar_estado(angulo, D("170"), D("190")) == esperado


def test_sin_receta_vigente_queda_sin_receta():
    assert determinar_estado(D("185"), None, None) == Estado.SIN_RECETA


@pytest.mark.parametrize("confianzas", [("baja", "alta"), ("alta", "baja"), ("baja", "baja")])
def test_confianza_baja_es_no_concluyente_aunque_el_angulo_este_en_rango(confianzas):
    assert determinar_estado(D("180"), D("170"), D("190"), *confianzas) == Estado.NO_CONCLUYENTE


def test_confianza_baja_prevalece_sobre_sin_receta():
    assert determinar_estado(D("180"), None, None, "baja", "alta") == Estado.NO_CONCLUYENTE


def test_confianza_media_no_cambia_el_veredicto():
    assert determinar_estado(D("195"), D("170"), D("190"), "media", "media") == Estado.RECHAZADO


def test_desviacion_del_centro():
    assert desviacion_del_centro(D("186"), D("170"), D("190")) == D("6")
    assert desviacion_del_centro(D("174"), D("170"), D("190")) == D("6")


def test_la_desviacion_considera_que_el_plato_es_circular():
    # Tolerancia 0° a 90° (centro 45°): 355° está a 50° del centro, no a 310°.
    assert desviacion_del_centro(D("355"), D("0"), D("90")) == D("50")
    assert desviacion_del_centro(D("225"), D("0"), D("90")) == D("180")


def test_sin_angulo_el_resultado_es_no_concluyente():
    assert determinar_estado(None, D("0"), D("90")) == Estado.NO_CONCLUYENTE


def test_la_imagen_simulada_usa_cero_grados_arriba_y_sentido_horario():
    import io

    from PIL import Image

    from apps.inspecciones.simulacion import imagen_diagnostica

    color_punta = (255, 190, 80)
    arriba = Image.open(io.BytesIO(imagen_diagnostica(0, None, None))).convert("RGB")
    derecha = Image.open(io.BytesIO(imagen_diagnostica(90, None, None))).convert("RGB")
    # Plato centrado en (320, 250) con radio 180.
    assert arriba.getpixel((320, 70)) == color_punta
    assert derecha.getpixel((500, 250)) == color_punta
