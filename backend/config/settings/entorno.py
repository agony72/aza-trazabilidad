"""Lectura tipada de variables de entorno, con carga opcional de `.env`."""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

_SIN_VALOR = object()


def env(nombre: str, por_defecto=_SIN_VALOR):
    valor = os.environ.get(nombre)
    if valor is None or valor == "":
        if por_defecto is _SIN_VALOR:
            raise ImproperlyConfigured(f"Falta la variable de entorno obligatoria {nombre}.")
        return por_defecto
    return valor


def env_bool(nombre: str, por_defecto: bool = False) -> bool:
    valor = os.environ.get(nombre)
    if valor is None or valor == "":
        return por_defecto
    return valor.strip().lower() in {"1", "true", "si", "sí", "yes", "on"}


def env_int(nombre: str, por_defecto: int) -> int:
    valor = os.environ.get(nombre)
    if valor is None or valor == "":
        return por_defecto
    try:
        return int(valor)
    except ValueError as exc:
        raise ImproperlyConfigured(f"La variable {nombre} debe ser un número entero.") from exc


def env_list(nombre: str, por_defecto: str = "") -> list[str]:
    valor = os.environ.get(nombre) or por_defecto
    return [item.strip() for item in valor.split(",") if item.strip()]
