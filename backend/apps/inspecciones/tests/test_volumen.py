"""
Prueba de volumen: consulta histórica sobre 100 mil inspecciones.

Es lenta, así que no corre con el resto: se ejecuta a pedido con
    pytest -m rendimiento -s
Mide 20 consultas con filtros combinados y verifica el percentil 95 contra la
meta de dos segundos. Los tiempos se imprimen para registrarlos.
"""

import statistics
import time
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.core.roles import CodigoRol

pytestmark = [pytest.mark.django_db, pytest.mark.rendimiento]
CANTIDAD = 100_000


def test_historico_con_cien_mil_registros_responde_bajo_dos_segundos(receta, usuarios, cliente_de):
    call_command("simular_inspecciones", "--masivo", "--cantidad", str(CANTIDAD), "--dias", "180", "--semilla", "7")
    supervisor = cliente_de(usuarios[CodigoRol.SUPERVISOR])
    hoy = timezone.localdate()
    consultas = [
        {},
        {"estado": ["RECHAZADO"]},
        {
            "desde": (hoy - timedelta(days=90)).isoformat(),
            "hasta": hoy.isoformat(),
            "estado": ["APROBADO", "RECHAZADO"],
        },
        {"desde": (hoy - timedelta(days=180)).isoformat(), "turno": "B"},
        {"lote": "SIM-", "estado": ["NO_CONCLUYENTE"], "orden": "angulo"},
    ]
    tiempos = []
    for i in range(20):
        inicio = time.perf_counter()
        respuesta = supervisor.get("/api/v1/inspecciones/", consultas[i % len(consultas)])
        tiempos.append(time.perf_counter() - inicio)
        assert respuesta.status_code == 200
    p95 = statistics.quantiles(tiempos, n=20)[18]
    print(
        f"\nVolumen: {CANTIDAD} inspecciones. Media {statistics.mean(tiempos) * 1000:.0f} ms, "
        f"p95 {p95 * 1000:.0f} ms, máximo {max(tiempos) * 1000:.0f} ms"
    )

    inicio = time.perf_counter()
    assert supervisor.get("/api/v1/indicadores/", {"desde": (hoy - timedelta(days=180)).isoformat()}).status_code == 200
    print(f"Indicadores sobre 180 días: {(time.perf_counter() - inicio) * 1000:.0f} ms")
    assert p95 < 2.0
