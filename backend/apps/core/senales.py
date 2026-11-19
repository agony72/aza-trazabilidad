"""
Señales que emite el núcleo. Otros módulos las escuchan; así el núcleo no depende de ellos.
"""

from django.dispatch import Signal

# Un usuario con sesión intentó una acción para la que su perfil no tiene permiso.
# Argumentos: request y capacidad.
acceso_denegado = Signal()
