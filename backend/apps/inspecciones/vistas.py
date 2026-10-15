"""API de consulta de inspecciones: histórico, detalle, exportación y observaciones."""

from django.db.models import Prefetch
from django.http import FileResponse, HttpResponse, HttpResponseRedirect
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.alarmas.models import Evento
from apps.auditoria.models import Accion
from apps.auditoria.servicios import registrar
from apps.calidad.models import Observacion
from apps.core.csv_seguro import generar_csv
from apps.core.excepciones import ErrorNegocio
from apps.core.permisos import Capacidad, TieneCapacidad
from apps.inspecciones import consultas, evidencia
from apps.inspecciones.models import Inspeccion
from apps.inspecciones.serializers import (
    InspeccionDetalleSerializer,
    InspeccionSerializer,
    ObservacionSerializer,
)

LIMITE_EXPORTACION = 50_000


class InspeccionViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """
    Histórico y detalle. Es de solo lectura: no existe ninguna ruta que
    modifique o borre una inspección.
    """

    permission_classes = [TieneCapacidad]
    serializer_class = InspeccionSerializer

    @property
    def capacidades(self):
        return {
            "list": {"GET": Capacidad.HISTORICO},
            "retrieve": {"GET": Capacidad.DETALLE_INSPECCION},
            "exportar": {"GET": Capacidad.EXPORTAR},
            "imagen": {"GET": Capacidad.DETALLE_INSPECCION},
            "observaciones": {"GET": Capacidad.DETALLE_INSPECCION, "POST": Capacidad.REGISTRAR_OBSERVACION},
        }.get(self.action, {})

    def get_queryset(self):
        return Inspeccion.objects.select_related(
            "batch__lote__receta", "version_receta", "operador", "equipo"
        ).prefetch_related(
            Prefetch("observaciones", queryset=Observacion.objects.select_related("autor")),
            Prefetch("eventos", queryset=Evento.objects.order_by("fecha_hora")),
        )

    def list(self, request, *args, **kwargs):
        consulta, filtros, por_defecto = consultas.filtrar(request.query_params)
        pagina = self.paginate_queryset(consulta)
        respuesta = self.get_paginated_response(InspeccionSerializer(pagina, many=True).data)
        respuesta.data["filtro_por_defecto"] = por_defecto
        respuesta.data["filtros"] = {k: (str(v) if not isinstance(v, list) else v) for k, v in filtros.items()}
        return respuesta

    def retrieve(self, request, *args, **kwargs):
        return Response(InspeccionDetalleSerializer(self.get_object()).data)

    @action(detail=False, methods=["get"], throttle_classes=[ScopedRateThrottle])
    def exportar(self, request, version=None):
        """CSV con los filtros como encabezado; queda en la bitácora."""
        consulta, filtros, por_defecto = consultas.filtrar(request.query_params)
        total = consulta.count()
        if total > LIMITE_EXPORTACION:
            raise ErrorNegocio(
                f"La consulta tiene {total} registros. Acote los filtros a menos de {LIMITE_EXPORTACION}.",
                "exportacion_grande",
            )
        columnas = [
            "ID",
            "Fecha y hora",
            "Gatillo",
            "Turno",
            "Lote",
            "Receta",
            "Versión",
            "Ángulo (°)",
            "Límite mín. aplicado",
            "Límite máx. aplicado",
            "Estado",
        ]
        filas = (
            (
                i.pk,
                timezone.localtime(i.fecha_hora).strftime("%Y-%m-%d %H:%M:%S"),
                i.batch.numero_gatillo,
                i.batch.turno,
                i.batch.lote.codigo,
                i.batch.lote.receta.nombre,
                i.version_receta.numero_version if i.version_receta else "",
                i.angulo_salida,
                i.limite_min_aplicado if i.limite_min_aplicado is not None else "",
                i.limite_max_aplicado if i.limite_max_aplicado is not None else "",
                i.get_estado_display(),
            )
            for i in consulta.iterator(chunk_size=2000)
        )
        encabezado = consultas.describir_filtros(filtros, por_defecto)
        contenido = generar_csv(encabezado, columnas, filas)
        registrar(
            Accion.EXPORTACION,
            "inspeccion",
            request=request,
            despues={"registros": total, "filtros": dict(encabezado)},
            detalle="Exportación del histórico de inspecciones",
        )
        nombre = f"historico_inspecciones_{timezone.localtime():%Y%m%d_%H%M}.csv"
        respuesta = HttpResponse(contenido, content_type="text/csv; charset=utf-8")
        respuesta["Content-Disposition"] = f'attachment; filename="{nombre}"'
        return respuesta

    def get_throttles(self):
        if self.action == "exportar":
            self.throttle_scope = "exportacion"
        return super().get_throttles()

    @action(detail=True, methods=["get"])
    def imagen(self, request, pk=None, version=None):
        """Evidencia visual. Nunca se publica como archivo estático: pasa por esta vista autenticada."""
        inspeccion = self.get_object()
        if inspeccion.evidencia_eliminada_en:
            fecha = timezone.localtime(inspeccion.evidencia_eliminada_en).strftime("%d-%m-%Y")
            raise ErrorNegocio(
                f"Evidencia visual no disponible: eliminada por política de retención el {fecha}",
                "evidencia_eliminada",
                status.HTTP_410_GONE,
            )
        if not inspeccion.uri_evidencia:
            raise ErrorNegocio("La inspección no tiene evidencia visual asociada", "sin_evidencia", 404)
        if url := evidencia.url_firmada(inspeccion):
            return HttpResponseRedirect(url)
        respuesta = FileResponse(evidencia.abrir_evidencia(inspeccion), content_type="image/png")
        respuesta["Content-Disposition"] = f'inline; filename="inspeccion-{inspeccion.pk}.png"'
        respuesta["Cache-Control"] = "private, no-store"
        return respuesta

    @action(detail=True, methods=["get", "post"])
    def observaciones(self, request, pk=None, version=None):
        """Anexa un comentario sin alterar la inspección."""
        inspeccion = self.get_object()
        if request.method == "GET":
            return Response(ObservacionSerializer(inspeccion.observaciones.all(), many=True).data)
        entrada = ObservacionSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        observacion = Observacion.objects.create(
            inspeccion=inspeccion, autor=request.user, texto=entrada.validated_data["texto"]
        )
        registrar(
            Accion.ALTA,
            "observacion",
            observacion.pk,
            request=request,
            despues={"inspeccion": inspeccion.pk, "texto": observacion.texto},
        )
        return Response(ObservacionSerializer(observacion).data, status=status.HTTP_201_CREATED)
