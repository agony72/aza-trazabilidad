"""Respalda la base y borra las copias viejas. En producción corre todos los días a las 02:00."""

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.core import respaldo


class Command(BaseCommand):
    help = "Respalda PostgreSQL con pg_dump y conserva 7 copias diarias, 4 semanales y 12 mensuales."

    def add_arguments(self, parser):
        parser.add_argument("--carpeta", required=True, help="Carpeta donde se guardan las copias.")
        parser.add_argument("--sin-rotar", action="store_true", help="Solo crea la copia, no borra ninguna.")

    def handle(self, *args, **opciones):
        base = respaldo.configuracion_base()
        if "postgresql" not in base["ENGINE"]:
            raise CommandError("El respaldo con pg_dump solo funciona con PostgreSQL.")
        try:
            ruta = respaldo.respaldar(base, opciones["carpeta"], timezone.localtime())
        except FileNotFoundError as error:
            raise CommandError(str(error)) from error
        except respaldo.subprocess.CalledProcessError as error:
            raise CommandError(f"pg_dump terminó con error: {error.stderr.strip()}") from error

        tamano_kb = ruta.stat().st_size / 1024
        self.stdout.write(self.style.SUCCESS(f"Copia creada: {ruta.name} ({tamano_kb:.0f} KB)."))
        if not opciones["sin_rotar"]:
            borradas = respaldo.rotar(opciones["carpeta"])
            self.stdout.write(f"Copias antiguas borradas: {len(borradas)}.")
