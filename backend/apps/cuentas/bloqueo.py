"""Respuesta de la API cuando una cuenta queda bloqueada por intentos fallidos."""

from django.http import JsonResponse

MENSAJE_BLOQUEO = "Cuenta bloqueada temporalmente por intentos fallidos"


def respuesta_bloqueo(request, credentials, *args, **kwargs):
    """Respuesta de django-axes cuando una cuenta alcanza el límite de intentos."""
    return JsonResponse({"detalle": MENSAJE_BLOQUEO, "codigo": "cuenta_bloqueada"}, status=429)
