"""Exportación tabular protegida contra inyección de fórmulas (CSV injection)."""

import csv
import io
from decimal import Decimal

PREFIJOS_PELIGROSOS = ("=", "+", "-", "@", "\t", "\r")


def celda_segura(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, Decimal | float):
        # Excel con configuración chilena separa los decimales con coma.
        return str(valor).replace(".", ",")
    texto = str(valor)
    if texto.startswith("-"):
        # Un número negativo legítimo no es una fórmula.
        try:
            float(texto)
            return texto
        except ValueError:
            pass
    if texto.startswith(PREFIJOS_PELIGROSOS):
        return "'" + texto
    return texto


def generar_csv(encabezado_filtros: list[tuple[str, str]], columnas: list[str], filas) -> str:
    """
    CSV con los filtros aplicados como encabezado del archivo. Usa `;`
    como separador para que Excel con configuración regional chilena lo abra
    directamente en columnas, y BOM para que reconozca las tildes.
    """
    salida = io.StringIO()
    escritor = csv.writer(salida, delimiter=";", quoting=csv.QUOTE_MINIMAL)
    for nombre, valor in encabezado_filtros:
        escritor.writerow([celda_segura(f"# {nombre}"), celda_segura(valor)])
    if encabezado_filtros:
        escritor.writerow([])
    escritor.writerow(columnas)
    for fila in filas:
        escritor.writerow([celda_segura(valor) for valor in fila])
    return "﻿" + salida.getvalue()
