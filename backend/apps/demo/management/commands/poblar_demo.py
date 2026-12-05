"""
Carga un escenario de demostración completo: cuentas de los tres perfiles,
recetas con historial de versiones, lotes, un mes de inspecciones simuladas,
evidencia visual, observaciones y un equipo de captura con su credencial.

Solo para desarrollo y demostración. Se niega a correr con DEBUG desactivado.
Las tolerancias son ilustrativas porque la tabla de recetas de la planta está
vacía. Parten del rango óptimo de 0° a 90° que marca el sistema de captura.
"""

import importlib
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.apps import apps as django_apps
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.auditoria.models import Accion
from apps.auditoria.servicios import registrar
from apps.calidad.models import Observacion
from apps.captura import credenciales
from apps.captura.models import EquipoCaptura
from apps.core.roles import CodigoRol
from apps.cuentas.models import Rol, Usuario
from apps.inspecciones import evidencia, retencion, simulacion
from apps.inspecciones.dominio import Estado
from apps.inspecciones.models import Inspeccion
from apps.inspecciones.serializers import IngestaSerializer
from apps.inspecciones.servicios import registrar_resultado
from apps.produccion.models import Lote
from apps.recetas.models import Receta, VersionReceta

# Credenciales SOLO de demostración. El comando no corre en producción.
CUENTAS_DEMO = [
    ("admin.aza", "Carla Rojas", CodigoRol.ADMINISTRADOR, "AzaDemo-Admin#2026"),
    ("supervisor.aza", "Jorge Muñoz", CodigoRol.SUPERVISOR, "AzaDemo-Superv#2026"),
    ("operador.aza", "Luis Fuentes", CodigoRol.OPERADOR, "AzaDemo-Operador#2026"),
]

# El sistema de captura real considera óptimo el primer cuadrante (0° a 90°,
# medido desde arriba en sentido horario): se usa como tolerancia base.
RECETAS_DEMO = [
    ("SAE 1008 5,5 mm", "Alambrón de bajo carbono, diámetro 5,5 mm", Decimal("0"), Decimal("90")),
    ("SAE 1018 6,5 mm", "Alambrón de bajo carbono, diámetro 6,5 mm", Decimal("0"), Decimal("90")),
    ("SAE 1045 8,0 mm", "Alambrón de medio carbono, diámetro 8,0 mm", Decimal("5"), Decimal("85")),
]

DIAS_HISTORIA = 30
BATCHES_POR_DIA = 28


class Command(BaseCommand):
    help = "Carga datos de demostración (solo desarrollo)."

    def add_arguments(self, parser):
        parser.add_argument("--reiniciar", action="store_true", help="Vacía la base antes de cargar (destructivo).")
        parser.add_argument("--forzar", action="store_true", help="Permite correr con DEBUG desactivado.")
        parser.add_argument(
            "--si-esta-vacia", action="store_true", help="Carga los datos solo si la base no tiene inspecciones."
        )

    def handle(self, *args, **opciones):
        if not settings.DEBUG and not opciones["forzar"]:
            raise CommandError("poblar_demo solo corre en desarrollo (DEBUG=True).")
        if opciones["reiniciar"]:
            call_command("flush", interactive=False, verbosity=0)
            self.recrear_datos_base()
        elif Inspeccion.objects.exists():
            if opciones["si_esta_vacia"]:
                self.stdout.write("La base ya tiene datos de demostración: no se cargó nada.")
                return
            raise CommandError("La base ya tiene inspecciones. Use --reiniciar para partir de cero (solo desarrollo).")

        ahora = timezone.now().replace(microsecond=0)
        usuarios = self.crear_cuentas()
        admin = usuarios["admin.aza"]
        recetas = self.crear_recetas(admin, ahora)
        equipo, clave = self.crear_equipo(admin)
        # Los lotes de la demo los inició el operador desde la pantalla de planta.
        self.operador = usuarios["operador.aza"]
        self.historia_antigua(recetas[1], ahora)
        self.historia(recetas, ahora, equipo)
        self.evidencias()
        self.crear_observaciones(usuarios)
        self.atender_eventos_antiguos(usuarios["supervisor.aza"], ahora)
        resumen = retencion.aplicar()
        self.escribir_clave_agente(clave)

        self.stdout.write(self.style.SUCCESS("Datos de demostración cargados."))
        self.stdout.write(f"  Inspecciones: {Inspeccion.objects.count()}  |  Lotes: {Lote.objects.count()}")
        self.stdout.write(f"  Evidencias eliminadas por retención: {resumen.evidencias_eliminadas}")
        self.stdout.write("  Cuentas de prueba: ver README.md, sección 'Cómo iniciarlo'.")

    @staticmethod
    def recrear_datos_base():
        """flush vacía también lo que cargan las migraciones de datos: se vuelve a cargar."""
        for modulo, funcion in [
            ("apps.cuentas.migrations.0002_roles_iniciales", "crear_roles"),
            ("apps.cuentas.migrations.0003_tres_perfiles", "fundir_calidad_en_supervisor"),
            ("apps.alarmas.migrations.0003_reglas_por_defecto", "crear"),
        ]:
            getattr(importlib.import_module(modulo), funcion)(django_apps, None)

    def crear_cuentas(self) -> dict:
        usuarios = {}
        for username, nombre, rol, clave in CUENTAS_DEMO:
            usuario = Usuario.objects.filter(username=username).first()
            if usuario is None:
                usuario = Usuario.objects.create_user(
                    username=username,
                    password=clave,
                    nombre=nombre,
                    rol=Rol.objects.get(codigo=rol),
                    is_staff=rol == CodigoRol.ADMINISTRADOR,
                    is_superuser=rol == CodigoRol.ADMINISTRADOR,
                )
                registrar(
                    Accion.ALTA,
                    "usuario",
                    usuario.pk,
                    actor_descripcion="carga inicial",
                    despues={"username": username, "rol": rol},
                )
            usuarios[username] = usuario
        return usuarios

    @transaction.atomic
    def crear_recetas(self, admin, ahora) -> list[Receta]:
        recetas = []
        for nombre, descripcion, minimo, maximo in RECETAS_DEMO:
            receta, creada = Receta.objects.get_or_create(nombre=nombre, defaults={"descripcion": descripcion})
            if creada:
                VersionReceta.objects.create(
                    receta=receta,
                    numero_version=1,
                    limite_min=minimo,
                    limite_max=maximo,
                    vigente_desde=ahora - timedelta(days=200),
                    autor=admin,
                )
            recetas.append(receta)

        # Historial: la primera receta se ajustó hace 10 días. El expediente de un
        # lote anterior debe seguir mostrando la tolerancia que regía entonces.
        primera = recetas[0]
        if primera.versiones.count() == 1:
            cambio = ahora - timedelta(days=10)
            anterior = primera.versiones.get()
            anterior.vigente_hasta = cambio
            anterior.save(update_fields=["vigente_hasta"])
            VersionReceta.objects.create(
                receta=primera,
                numero_version=2,
                limite_min=Decimal("5"),
                limite_max=Decimal("85"),
                vigente_desde=cambio,
                autor=admin,
            )
            registrar(
                Accion.NUEVA_VERSION,
                "receta",
                primera.pk,
                usuario=admin,
                antes={"limite_min": "0.00", "limite_max": "90.00"},
                despues={"limite_min": "5.00", "limite_max": "85.00"},
                detalle="Ajuste de tolerancia",
            )
        return recetas

    @staticmethod
    def crear_equipo(admin):
        equipo = EquipoCaptura.objects.get_or_create(
            nombre="Línea 1 · formador de espiras",
            defaults={"descripcion": "Equipo industrial con APP-AZA y cámara de 1.660 cuadros por segundo"},
        )[0]
        clave = credenciales.emitir_clave(equipo, autor=admin)
        EquipoCaptura.objects.filter(pk=equipo.pk).update(
            capacidad_cola=5000, pendientes_envio=0, version_agente="1.0.0", ultimo_contacto=timezone.now()
        )
        equipo.refresh_from_db()
        return equipo, clave

    def registrar_lote(self, lote, desde, cantidad, minutos, equipo=None, semilla=None, limite=None):
        vigente = lote.receta.versiones.order_by("-numero_version").first()
        estado = simulacion.EstadoSimulador(
            float(vigente.centro),
            float(vigente.limite_max - vigente.limite_min) / 2,
            gatillo=self.gatillo,
            semilla=semilla,
        )
        # Un lote cerrado no recibe inspecciones posteriores a su cierre.
        if lote.fecha_termino is not None and (limite is None or lote.fecha_termino < limite):
            limite = lote.fecha_termino
        for momento in simulacion.momentos(desde, cantidad, minutos, semilla):
            if limite and momento >= limite:
                break
            operador = "operador.aza"
            datos = simulacion.payload(estado, timezone.localtime(momento), lote.codigo, lote.receta.nombre, operador)
            entrada = IngestaSerializer(data=datos)
            entrada.is_valid(raise_exception=True)
            registrar_resultado(entrada.validated_data, equipo)
        self.gatillo = estado.gatillo

    def historia_antigua(self, receta, ahora):
        """Un lote de hace cuatro meses: su evidencia ya venció la retención de 90 días."""
        self.gatillo = 1
        inicio = ahora - timedelta(days=120)
        lote = Lote.objects.create(
            codigo="L-2606-001",
            receta=receta,
            fecha_inicio=inicio,
            fecha_termino=inicio + timedelta(hours=8),
            observacion="Lote de referencia antiguo",
            creado_por=self.operador,
        )
        self.registrar_lote(lote, inicio, 12, 30, semilla=7)
        for inspeccion in Inspeccion.objects.filter(batch__lote=lote)[:6]:
            evidencia.guardar_evidencia(inspeccion, self.imagen(inspeccion))

    def historia(self, recetas, ahora, equipo):
        # Cada lote parte al inicio del turno A (07:00), como en la planta.
        inicio = timezone.localtime(ahora - timedelta(days=DIAS_HISTORIA)).replace(
            hour=7, minute=0, second=0, microsecond=0
        )
        minutos = 24 * 60 / BATCHES_POR_DIA
        dia = 0
        indice = 0
        while dia < DIAS_HISTORIA:
            duracion = 3 if dia + 3 <= DIAS_HISTORIA else DIAS_HISTORIA - dia
            receta = recetas[indice % len(recetas)] if dia + duracion < DIAS_HISTORIA else recetas[0]
            fecha_inicio = inicio + timedelta(days=dia)
            ultimo = dia + duracion >= DIAS_HISTORIA
            lote = Lote.objects.create(
                codigo=f"L-{timezone.localtime(fecha_inicio):%y%m}-{indice + 2:03d}",
                receta=receta,
                fecha_inicio=fecha_inicio,
                fecha_termino=None if ultimo else fecha_inicio + timedelta(days=duracion),
                creado_por=self.operador,
            )
            self.registrar_lote(
                lote,
                fecha_inicio,
                int(BATCHES_POR_DIA * duracion),
                minutos,
                equipo,
                semilla=indice,
                limite=ahora - timedelta(minutes=2),
            )
            dia += duracion
            indice += 1
        self.stdout.write(f"  Historia de {DIAS_HISTORIA} días cargada en {indice} lotes.")

    @staticmethod
    def imagen(inspeccion):
        contenido = simulacion.imagen_diagnostica(
            float(inspeccion.angulo_salida),
            float(inspeccion.limite_min_aplicado) if inspeccion.limite_min_aplicado is not None else None,
            float(inspeccion.limite_max_aplicado) if inspeccion.limite_max_aplicado is not None else None,
        )
        return ContentFile(contenido, name="resultado_analisis.png")

    def evidencias(self):
        recientes = Inspeccion.objects.filter(uri_evidencia__isnull=True, angulo_salida__isnull=False).order_by(
            "-fecha_hora"
        )[:60]
        for inspeccion in recientes:
            evidencia.guardar_evidencia(inspeccion, self.imagen(inspeccion))

    @staticmethod
    def crear_observaciones(usuarios):
        textos = [
            (usuarios["operador.aza"], "Se retrasó el batch siguiente 4 segundos tras el rechazo."),
            (usuarios["supervisor.aza"], "Revisado con mantención: guía de salida con desgaste. Se programa cambio."),
            (usuarios["supervisor.aza"], "Rollo retenido para inspección visual antes del despacho."),
        ]
        rechazadas = Inspeccion.objects.filter(estado=Estado.RECHAZADO).order_by("-fecha_hora")[:6]
        for i, inspeccion in enumerate(rechazadas):
            autor, texto = textos[i % len(textos)]
            Observacion.objects.create(inspeccion=inspeccion, autor=autor, texto=texto)

    @staticmethod
    def atender_eventos_antiguos(supervisor, ahora):
        """En una operación real, los avisos de días anteriores ya fueron revisados."""
        from apps.alarmas.models import Evento

        for evento in Evento.objects.filter(fecha_hora__lt=ahora - timedelta(hours=12)):
            evento.atendido = True
            evento.atendido_por = supervisor
            evento.atendido_en = evento.fecha_hora + timedelta(minutes=20)
            evento.save(update_fields=["atendido", "atendido_por", "atendido_en"])

    def escribir_clave_agente(self, clave):
        ruta = Path(settings.BASE_DIR).parent / "agente_planta" / ".env"
        if ruta.parent.exists():
            ruta.write_text(
                "# Generado por poblar_demo. No se versiona (.gitignore).\n"
                "AZA_API_URL=http://127.0.0.1:8000/api/v1\n"
                f"AZA_CLAVE_SERVICIO={clave}\n"
                "# Sin lote fijo: la planta sigue al lote que se inicia en la pantalla de planta.\n"
                "AZA_LOTE=\n"
                "# Sin operador fijo: cada inspección queda a nombre de quien inició el lote en curso.\n"
                "AZA_OPERADOR=\n",
                encoding="utf-8",
            )
            self.stdout.write(f"  Credencial del equipo de captura escrita en {ruta}")
        else:
            self.stdout.write("  Credencial del equipo de captura emitida (cree agente_planta/.env para usarla).")
