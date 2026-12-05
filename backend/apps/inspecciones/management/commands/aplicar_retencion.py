"""Aplica las políticas de retención. En el servidor corre todas las noches a las 03:00."""

from django.core.management.base import BaseCommand, CommandError

from apps.core import programacion
from apps.inspecciones import retencion


class Command(BaseCommand):
    help = "Aplica las políticas de retención de evidencia visual e identidad del operador (tarea nocturna)."

    def add_arguments(self, parser):
        parser.add_argument("--simular", action="store_true", help="Solo informa qué se eliminaría.")
        parser.add_argument(
            "--cada-dia-a-las", metavar="HH:MM", help="Queda corriendo y se aplica todos los días a esa hora."
        )

    def handle(self, *args, **opciones):
        if opciones["cada_dia_a_las"]:
            try:
                hora = programacion.leer_hora(opciones["cada_dia_a_las"])
            except ValueError as error:
                raise CommandError(str(error)) from error
            programacion.repetir_cada_dia(hora, lambda: self.aplicar(opciones))
            return
        self.aplicar(opciones)

    def aplicar(self, opciones):
        resumen = retencion.aplicar(simular=opciones["simular"])
        prefijo = "Se eliminarían" if opciones["simular"] else "Eliminadas"
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefijo}: {resumen.evidencias_eliminadas} evidencias; "
                f"operadores desvinculados: {resumen.operadores_desvinculados}."
            )
        )
