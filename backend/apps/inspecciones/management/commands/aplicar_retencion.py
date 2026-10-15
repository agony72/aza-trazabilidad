"""Aplica las políticas de retención. En producción corre una vez al día."""

from django.core.management.base import BaseCommand

from apps.inspecciones import retencion


class Command(BaseCommand):
    help = "Aplica las políticas de retención de evidencia visual e identidad del operador (tarea nocturna)."

    def add_arguments(self, parser):
        parser.add_argument("--simular", action="store_true", help="Solo informa qué se eliminaría.")

    def handle(self, *args, **opciones):
        resumen = retencion.aplicar(simular=opciones["simular"])
        prefijo = "Se eliminarían" if opciones["simular"] else "Eliminadas"
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefijo}: {resumen.evidencias_eliminadas} evidencias; "
                f"operadores desvinculados: {resumen.operadores_desvinculados}."
            )
        )
