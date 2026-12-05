"""
Simulador de inspecciones para pruebas.

Normal: cada resultado pasa por la misma validación y el mismo servicio que la ingesta.
Con --masivo: inserta por bloques para la prueba de volumen (100 mil registros), sin
alarmas ni imágenes.
"""

from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import Max
from django.utils import timezone

from apps.core.turnos import turno_de
from apps.inspecciones import simulacion
from apps.inspecciones.dominio import determinar_estado
from apps.inspecciones.models import Inspeccion
from apps.inspecciones.serializers import IngestaSerializer
from apps.inspecciones.servicios import registrar_resultado
from apps.produccion.models import Batch, Lote
from apps.recetas.models import Receta
from apps.recetas.servicios import version_vigente


class Command(BaseCommand):
    help = "Genera resultados de inspección simulados con la estructura del sistema de captura."

    def add_arguments(self, parser):
        parser.add_argument("--cantidad", type=int, default=50)
        parser.add_argument("--lote", help="Código de lote. Por defecto, el lote en curso más reciente.")
        parser.add_argument("--minutos", type=float, default=6.0, help="Minutos promedio entre batches.")
        parser.add_argument("--masivo", action="store_true", help="Inserción por bloques para pruebas de volumen.")
        parser.add_argument("--dias", type=int, default=180, help="Días hacia atrás que cubre el modo masivo.")
        parser.add_argument("--semilla", type=int, default=None)

    def handle(self, *args, **opciones):
        if opciones["cantidad"] < 1:
            raise CommandError("La cantidad debe ser mayor que cero.")
        if opciones["masivo"]:
            self.simular_masivo(opciones)
        else:
            self.normal(opciones)

    @staticmethod
    def siguiente_gatillo() -> int:
        return (Batch.objects.aggregate(m=Max("numero_gatillo"))["m"] or 0) + 1

    def normal(self, opciones):
        if opciones["lote"]:
            lote = Lote.objects.select_related("receta").filter(codigo__iexact=opciones["lote"]).first()
        else:
            en_curso = Lote.objects.select_related("receta").filter(fecha_termino__isnull=True)
            lote = en_curso.order_by("-fecha_inicio").first()
        if lote is None:
            raise CommandError("No hay lote disponible. Cree uno o indique --lote.")

        vigente = version_vigente(lote.receta)
        centro = float(vigente.centro) if vigente else 180.0
        semiancho = float(vigente.limite_max - vigente.limite_min) / 2 if vigente else 10.0
        estado = simulacion.EstadoSimulador(
            centro, semiancho, gatillo=self.siguiente_gatillo(), semilla=opciones["semilla"]
        )
        cantidad = opciones["cantidad"]
        inicio = max(lote.fecha_inicio, timezone.now() - timedelta(minutes=opciones["minutos"] * (cantidad + 1)))

        conteo = {}
        for momento in simulacion.momentos(inicio, cantidad, opciones["minutos"], opciones["semilla"]):
            if momento > timezone.now():
                break
            datos = simulacion.payload(estado, timezone.localtime(momento), lote.codigo, lote.receta.nombre)
            entrada = IngestaSerializer(data=datos)
            entrada.is_valid(raise_exception=True)
            resultado = registrar_resultado(entrada.validated_data)
            conteo[resultado.inspeccion.estado] = conteo.get(resultado.inspeccion.estado, 0) + 1
        self.stdout.write(self.style.SUCCESS(f"Lote {lote.codigo}: {sum(conteo.values())} inspecciones {conteo}"))

    def simular_masivo(self, opciones):
        recetas = list(Receta.objects.filter(activa=True))
        if not recetas:
            raise CommandError("No hay recetas activas.")
        cantidad = opciones["cantidad"]
        ahora = timezone.now()
        inicio = ahora - timedelta(days=opciones["dias"])
        paso = (ahora - inicio) / cantidad
        por_lote = 120
        gatillo = self.siguiente_gatillo()
        simuladores = {}
        bloque_batches, bloque_datos = [], []
        lote = None
        creadas = 0

        for i in range(cantidad):
            momento = (inicio + paso * i).replace(microsecond=0)
            if i % por_lote == 0:
                receta = recetas[(i // por_lote) % len(recetas)]
                lote = Lote.objects.create(
                    codigo=f"SIM-{momento:%y%m%d}-{i // por_lote:05d}",
                    receta=receta,
                    fecha_inicio=momento,
                    fecha_termino=momento + paso * por_lote,
                    observacion="Lote simulado para prueba de volumen",
                )
            receta = lote.receta
            vigente = version_vigente(receta, momento)
            if receta.pk not in simuladores:
                centro = float(vigente.centro) if vigente else 180.0
                semi = float(vigente.limite_max - vigente.limite_min) / 2 if vigente else 10.0
                simuladores[receta.pk] = simulacion.EstadoSimulador(centro, semi, semilla=opciones["semilla"])
            sim = simuladores[receta.pk]
            angulo = Decimal(str(round(sim.siguiente_angulo(), 2)))
            conf_angulo, conf_salida = sim.confianza()
            bloque_batches.append(
                Batch(lote=lote, numero_gatillo=gatillo + i, fecha_hora_gatillo=momento, turno=turno_de(momento))
            )
            bloque_datos.append((momento, vigente, angulo, conf_angulo, conf_salida))
            if len(bloque_batches) >= 5000 or i == cantidad - 1:
                creadas += self.guardar_bloque(bloque_batches, bloque_datos)
                bloque_batches, bloque_datos = [], []
                self.stdout.write(f"  {creadas} / {cantidad}")
        self.actualizar_estadisticas()
        self.stdout.write(self.style.SUCCESS(f"Modo masivo: {creadas} inspecciones creadas."))

    @staticmethod
    def actualizar_estadisticas():
        # Después de una carga grande, PostgreSQL puede seguir creyendo que las tablas están vacías
        # y elegir un plan que recorre todo contra todo. ANALYZE le actualiza las estadísticas.
        if connection.vendor != "postgresql":
            return
        tablas = ", ".join(connection.ops.quote_name(m._meta.db_table) for m in (Lote, Batch, Inspeccion))
        with connection.cursor() as cursor:
            cursor.execute(f"ANALYZE {tablas}")  # noqa: S608

    @staticmethod
    @transaction.atomic
    def guardar_bloque(batches, datos) -> int:
        creados = Batch.objects.bulk_create(batches)
        inspecciones = []
        for batch, (momento, vigente, angulo, conf_angulo, conf_salida) in zip(creados, datos, strict=True):
            minimo = vigente.limite_min if vigente else None
            maximo = vigente.limite_max if vigente else None
            inspecciones.append(
                Inspeccion(
                    batch=batch,
                    version_receta=vigente,
                    fecha_hora=momento,
                    angulo_salida=angulo,
                    confianza_angulo=conf_angulo,
                    confianza_salida=conf_salida,
                    limite_min_aplicado=minimo,
                    limite_max_aplicado=maximo,
                    estado=determinar_estado(angulo, minimo, maximo, conf_angulo, conf_salida),
                    total_frames=130,
                    metricas={"exit_angle_deg": float(angulo), "simulado": True},
                )
            )
        Inspeccion.objects.bulk_create(inspecciones)
        return len(inspecciones)
