"""
Emisión y verificación de las claves de servicio de los equipos de planta.

Formato: aza_<prefijo>_<secreto>. El prefijo se guarda tal cual para encontrar el
equipo; del secreto (256 bits al azar) solo se guarda su SHA-256. Como el secreto
no lo inventa una persona, basta un hash rápido. La comparación es en tiempo constante.
"""

import hashlib
import hmac
import secrets

from django.db import transaction
from django.utils import timezone

from apps.auditoria.models import Accion
from apps.auditoria.servicios import registrar
from apps.captura.models import EquipoCaptura

PREFIJO_FORMATO = "aza"


def hash_de(secreto: str) -> str:
    return hashlib.sha256(secreto.encode()).hexdigest()


@transaction.atomic
def emitir_clave(equipo: EquipoCaptura, *, autor=None, request=None) -> str:
    """Genera una clave nueva (invalida la anterior) y la devuelve en claro, una sola vez."""
    prefijo = secrets.token_hex(6)
    secreto = secrets.token_urlsafe(32)
    equipo.prefijo_clave = prefijo
    equipo.hash_clave = hash_de(secreto)
    equipo.clave_emitida_en = timezone.now()
    equipo.revocado_en = None
    equipo.activo = True
    equipo.save(update_fields=["prefijo_clave", "hash_clave", "clave_emitida_en", "revocado_en", "activo"])
    registrar(
        Accion.EMISION_CREDENCIAL,
        "equipo_captura",
        equipo.pk,
        request=request,
        usuario=autor,
        despues={"nombre": equipo.nombre, "prefijo": prefijo},
    )
    return f"{PREFIJO_FORMATO}_{prefijo}_{secreto}"


@transaction.atomic
def revocar(equipo: EquipoCaptura, *, autor=None, request=None) -> None:
    equipo.activo = False
    equipo.revocado_en = timezone.now()
    equipo.hash_clave = ""
    equipo.prefijo_clave = None
    equipo.save(update_fields=["activo", "revocado_en", "hash_clave", "prefijo_clave"])
    registrar(
        Accion.REVOCACION_CREDENCIAL,
        "equipo_captura",
        equipo.pk,
        request=request,
        usuario=autor,
        despues={"nombre": equipo.nombre},
    )


def verificar(clave: str) -> EquipoCaptura | None:
    """Devuelve el equipo dueño de la clave, o None si no es válida."""
    partes = clave.split("_", 2)
    if len(partes) != 3:
        return None
    formato, prefijo, secreto = partes
    if formato != PREFIJO_FORMATO:
        return None
    equipo = EquipoCaptura.objects.filter(prefijo_clave=prefijo, activo=True).first()
    if equipo is None or not equipo.hash_clave:
        # Se calcula igual un hash para no revelar por tiempo si el prefijo existe.
        hmac.compare_digest(hash_de(secreto), "0" * 64)
        return None
    if not hmac.compare_digest(hash_de(secreto), equipo.hash_clave):
        return None
    return equipo
