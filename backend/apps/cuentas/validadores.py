"""Política de claves."""

import re

from django.core.exceptions import ValidationError

LARGO_MINIMO = 12


class PoliticaClaveValidator:
    """
    Al menos doce caracteres, con mayúscula, minúscula, número y carácter
    especial. Rechaza explícitamente las claves numéricas de cuatro dígitos,
    que es la credencial por defecto del sistema que se reemplaza.
    """

    def validate(self, password, user=None):
        errores = []
        if re.fullmatch(r"\d{4}", password or ""):
            errores.append("No se admiten claves numéricas de cuatro dígitos.")
        if len(password) < LARGO_MINIMO:
            errores.append(f"La clave debe tener al menos {LARGO_MINIMO} caracteres.")
        if not re.search(r"[A-ZÁÉÍÓÚÑ]", password):
            errores.append("La clave debe incluir al menos una letra mayúscula.")
        if not re.search(r"[a-záéíóúñ]", password):
            errores.append("La clave debe incluir al menos una letra minúscula.")
        if not re.search(r"\d", password):
            errores.append("La clave debe incluir al menos un número.")
        if not re.search(r"[^A-Za-z0-9ÁÉÍÓÚÑáéíóúñ]", password):
            errores.append("La clave debe incluir al menos un carácter especial.")
        if errores:
            raise ValidationError(errores, code="politica_clave")

    def get_help_text(self):
        return (
            f"Al menos {LARGO_MINIMO} caracteres, con mayúsculas, minúsculas, "
            "al menos un número y al menos un carácter especial."
        )
