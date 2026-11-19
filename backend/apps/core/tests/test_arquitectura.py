"""
Reglas de dependencia entre módulos. Si alguien importa en el sentido contrario, esta prueba
falla antes de que el ciclo llegue a main.
"""

import re
from collections import defaultdict
from pathlib import Path

APPS = Path(__file__).resolve().parents[2]
IMPORTACION = re.compile(r"^\s*(?:from|import) apps\.(\w+)", re.MULTILINE)


def dependencias() -> dict[str, set[str]]:
    grafo = defaultdict(set)
    for archivo in APPS.rglob("*.py"):
        relativo = archivo.relative_to(APPS).parts
        if "tests" in relativo or "migrations" in relativo:
            continue
        modulo = relativo[0]
        for usado in IMPORTACION.findall(archivo.read_text(encoding="utf-8")):
            if usado != modulo:
                grafo[modulo].add(usado)
    return grafo


def alcanzables(grafo, desde):
    vistos, pendientes = set(), [desde]
    while pendientes:
        actual = pendientes.pop()
        for siguiente in grafo.get(actual, ()):
            if siguiente not in vistos:
                vistos.add(siguiente)
                pendientes.append(siguiente)
    return vistos


def test_el_nucleo_no_depende_de_ningun_otro_modulo():
    assert dependencias().get("core", set()) == set()


def test_no_hay_dependencias_circulares_entre_modulos():
    grafo = dependencias()
    ciclos = sorted(modulo for modulo in list(grafo) if modulo in alcanzables(grafo, modulo))
    assert ciclos == []


def test_ningun_modulo_del_negocio_depende_de_los_datos_de_demostracion():
    grafo = dependencias()
    assert [modulo for modulo, usados in grafo.items() if "demo" in usados] == []
