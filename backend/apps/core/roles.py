"""Perfiles de acceso: operador, supervisor y administrador."""

from django.db import models


class CodigoRol(models.TextChoices):
    OPERADOR = "OPERADOR", "Operador de línea"
    SUPERVISOR = "SUPERVISOR", "Supervisor de producción"
    ADMINISTRADOR = "ADMINISTRADOR", "Administrador del sistema"
