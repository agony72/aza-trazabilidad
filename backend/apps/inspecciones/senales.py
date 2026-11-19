"""
Señales de las inspecciones. Las alarmas las escuchan; así las inspecciones no dependen de ellas.
"""

from django.dispatch import Signal

# Se envía dentro de la misma transacción en que se guardó la inspección: si un receptor falla,
# la inspección tampoco se guarda. Argumento: inspeccion.
inspeccion_registrada = Signal()
