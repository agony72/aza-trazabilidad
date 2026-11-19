"""Expediente de lote y observaciones de una inspección."""

from django.db.models import Count, Prefetch, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.alarmas.models import Evento
from apps.auditoria.models import Accion
from apps.auditoria.servicios import registrar
from apps.calidad.models import Observacion
from apps.core.csv_seguro import generar_csv
from apps.core.excepciones import ErrorNegocio
from apps.core.permisos import Capacidad, TieneCapacidad
from apps.inspecciones.dominio import Estado
from apps.inspecciones.models import Inspeccion
from apps.inspecciones.serializers import InspeccionDetalleSerializer, ObservacionSerializer
from apps.produccion.models import Lote

MSG_LOTE_INEXISTENTE = "No existe un lote con ese código"


def buscar_lote(codigo: str) -> Lote:
    lote = Lote.objects.select_related("receta").filter(codigo__iexact=codigo.strip()[:40]).first()
    if lote is None:
        raise ErrorNegocio(MSG_LOTE_INEXISTENTE, "lote_inexistente", 404)
    return lote


def inspecciones_de(lote: Lote):
    # Orden cronológico y todo lo asociado en tres consultas, sin N+1.
    return (
        Inspeccion.objects.filter(batch__lote=lote)
        .select_related("batch__lote__receta", "version_receta", "operador", "equipo")
        .prefetch_related(
            Prefetch("observaciones", queryset=Observacion.objects.select_related("autor")),
            Prefetch("eventos", queryset=Evento.objects.order_by("fecha_hora")),
        )
        .order_by("fecha_hora", "id")
    )


def resumen_de(lote: Lote) -> dict:
    conteo = Inspeccion.objects.filter(batch__lote=lote).aggregate(
        total=Count("id"),
        aprobadas=Count("id", filter=Q(estado=Estado.APROBADO)),
        rechazadas=Count("id", filter=Q(estado=Estado.RECHAZADO)),
        sin_receta=Count("id", filter=Q(estado=Estado.SIN_RECETA)),
        no_concluyentes=Count("id", filter=Q(estado=Estado.NO_CONCLUYENTE)),
    )
    return {
        "codigo": lote.codigo,
        "receta": lote.receta.nombre,
        "fecha_inicio": lote.fecha_inicio,
        "fecha_termino": lote.fecha_termino,
        "en_curso": lote.en_curso,
        "observacion": lote.observacion,
        **conteo,
    }


class ExpedienteVista(APIView):
    permission_classes = [TieneCapacidad]
    capacidad = Capacidad.EXPEDIENTE_LOTE

    @extend_schema(summary="Expediente de un lote", responses=OpenApiTypes.OBJECT)
    def get(self, request, codigo, version=None):
        lote = buscar_lote(codigo)
        return Response(
            {
                "lote": resumen_de(lote),
                "inspecciones": InspeccionDetalleSerializer(inspecciones_de(lote), many=True).data,
            }
        )


class ExportarExpedienteVista(APIView):
    """Exporta el expediente completo; la exportación queda en la bitácora."""

    permission_classes = [TieneCapacidad]
    capacidad = Capacidad.EXPORTAR
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "exportacion"

    @extend_schema(summary="Expediente en CSV", responses={(200, "text/csv"): OpenApiTypes.STR})
    def get(self, request, codigo, version=None):
        lote = buscar_lote(codigo)
        resumen = resumen_de(lote)
        encabezado = [
            ("Expediente de lote", lote.codigo),
            ("Receta", lote.receta.nombre),
            ("Inicio", timezone.localtime(lote.fecha_inicio).strftime("%Y-%m-%d %H:%M")),
            (
                "Término",
                timezone.localtime(lote.fecha_termino).strftime("%Y-%m-%d %H:%M") if lote.fecha_termino else "En curso",
            ),
            ("Inspecciones", str(resumen["total"])),
            ("Generado", timezone.localtime().strftime("%Y-%m-%d %H:%M:%S %Z")),
        ]
        columnas = [
            "Fecha y hora",
            "Gatillo",
            "Turno",
            "Ángulo (°)",
            "Estado",
            "Versión de receta",
            "Límite mín. aplicado",
            "Límite máx. aplicado",
            "Operador",
            "Evidencia",
            "Observaciones",
            "Eventos",
        ]

        def evidencia(i):
            if i.evidencia_eliminada_en:
                return f"Eliminada por retención el {timezone.localtime(i.evidencia_eliminada_en):%d-%m-%Y}"
            return i.uri_evidencia or "Sin evidencia"

        filas = (
            (
                timezone.localtime(i.fecha_hora).strftime("%Y-%m-%d %H:%M:%S"),
                i.batch.numero_gatillo,
                i.batch.turno,
                i.angulo_salida,
                i.get_estado_display(),
                i.version_receta.numero_version if i.version_receta else "",
                i.limite_min_aplicado if i.limite_min_aplicado is not None else "",
                i.limite_max_aplicado if i.limite_max_aplicado is not None else "",
                i.operador.nombre if i.operador else "",
                evidencia(i),
                " | ".join(
                    f"{timezone.localtime(o.fecha_hora):%d-%m %H:%M} {o.autor.nombre}: {o.texto}"
                    for o in i.observaciones.all()
                ),
                " | ".join(e.mensaje for e in i.eventos.all()),
            )
            for i in inspecciones_de(lote)
        )
        contenido = generar_csv(encabezado, columnas, filas)
        registrar(
            Accion.EXPORTACION,
            "lote",
            lote.pk,
            request=request,
            despues={"codigo": lote.codigo, "inspecciones": resumen["total"]},
            detalle="Exportación del expediente de lote",
        )
        respuesta = HttpResponse(contenido, content_type="text/csv; charset=utf-8")
        respuesta["Content-Disposition"] = f'attachment; filename="expediente_{lote.codigo}.csv"'
        return respuesta


class RegistrarImpresionVista(APIView):
    """El frontend avisa cuando genera el documento imprimible, para dejarlo en la bitácora."""

    permission_classes = [TieneCapacidad]
    capacidad = Capacidad.EXPORTAR

    @extend_schema(summary="Registrar la impresión del expediente", request=None, responses={204: None})
    def post(self, request, codigo, version=None):
        lote = buscar_lote(codigo)
        registrar(
            Accion.EXPORTACION,
            "lote",
            lote.pk,
            request=request,
            despues={"codigo": lote.codigo, "formato": "documento imprimible"},
            detalle="Impresión del expediente de lote",
        )
        return Response(status=204)


class ObservacionesInspeccionVista(APIView):
    """Observaciones de una inspección. Se anexan sin alterar el registro original."""

    permission_classes = [TieneCapacidad]
    capacidades = {"GET": Capacidad.DETALLE_INSPECCION, "POST": Capacidad.REGISTRAR_OBSERVACION}

    @extend_schema(summary="Observaciones de una inspección", responses={200: ObservacionSerializer(many=True)})
    def get(self, request, pk, version=None):
        inspeccion = get_object_or_404(Inspeccion, pk=pk)
        observaciones = inspeccion.observaciones.select_related("autor")
        return Response(ObservacionSerializer(observaciones, many=True).data)

    @extend_schema(
        summary="Registrar una observación", request=ObservacionSerializer, responses={201: ObservacionSerializer}
    )
    def post(self, request, pk, version=None):
        inspeccion = get_object_or_404(Inspeccion, pk=pk)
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
