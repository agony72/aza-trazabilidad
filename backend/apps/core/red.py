"""Obtención segura de la IP de origen de una solicitud."""

from django.conf import settings


def ip_cliente(request) -> str | None:
    """
    Devuelve la IP del cliente.

    Solo se confía en X-Forwarded-For cuando hay proxies declarados
    (PROXIES_CONFIABLES). En ese caso se toma la dirección que agregó el
    último proxy de confianza, no la que envía el cliente, que es falsificable.
    """
    proxies = settings.PROXIES_CONFIABLES
    if proxies > 0:
        cadena = request.META.get("HTTP_X_FORWARDED_FOR", "")
        direcciones = [d.strip() for d in cadena.split(",") if d.strip()]
        if len(direcciones) >= proxies:
            return direcciones[-proxies][:45]
    remota = request.META.get("REMOTE_ADDR")
    return remota[:45] if remota else None
