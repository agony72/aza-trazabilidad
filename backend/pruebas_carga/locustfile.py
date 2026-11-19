"""
Pruebas de carga, estrés y volumen con Locust.

Perfiles simulados (supuesto de carga, no dato real de Aceros AZA):
- SistemaCaptura: envía resultados a la ingesta (meta: p95 <= 500 ms con 1 resultado/s).
- PantallaPlanta: consulta el resultado vigente cada 5 s, como la tablet del operador.
- Supervisor: consulta el histórico con filtros e indicadores (meta: p95 <= 2 s / 3 s).

Antes de correrla:
- La prueba escribe inspecciones en la base de datos. Úsela sobre la base de
  demostración y después vuelva a cargarla con `poblar_demo --reiniciar`.
- Todos los usuarios simulados inician sesión desde la misma IP: levante el
  backend con un límite de inicio de sesión mayor, o el propio límite (10 por
  minuto) cortará la prueba. En PowerShell:
      $env:THROTTLE_INICIO_SESION = "1000/min"; .venv/Scripts/python manage.py runserver

Uso (la clave y el lote se leen de agente_planta/.env, que deja poblar_demo):
    locust -f pruebas_carga/locustfile.py --host http://127.0.0.1:8000
Sin interfaz, 30 usuarios durante 2 minutos, con reporte HTML:
    locust -f pruebas_carga/locustfile.py --host http://127.0.0.1:8000 ^
        --headless -u 30 -r 5 -t 2m --html resultado_carga.html
"""

import itertools
import os
import random
from datetime import datetime, timedelta
from pathlib import Path

from locust import HttpUser, between, constant, task

gatillos = itertools.count(int(datetime.now().timestamp()) % 1_000_000 + 2_000_000)


def leer_env_agente():
    ruta = Path(__file__).resolve().parents[2] / "agente_planta" / ".env"
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.startswith("#"):
                clave, valor = linea.split("=", 1)
                os.environ.setdefault(clave.strip(), valor.strip())


leer_env_agente()
CLAVE = os.environ.get("AZA_CLAVE_SERVICIO", "")
# Vacío: se usa el lote que el operador dejó en curso, igual que hace el agente de planta.
LOTE = os.environ.get("AZA_LOTE", "")
USUARIO = os.environ.get("AZA_USUARIO_CARGA", "supervisor.aza")
CLAVE_USUARIO = os.environ.get("AZA_CLAVE_CARGA", "AzaDemo-Superv#2026")  # cuenta de demostración


class SistemaCaptura(HttpUser):
    """Equipo de planta: un resultado por segundo por usuario simulado."""

    wait_time = constant(1)
    weight = 2

    def on_start(self):
        # Los ángulos se generan alrededor de la tolerancia real del lote, como en planta.
        ruta = f"/api/v1/ingesta/lotes/{LOTE}/receta-vigente/" if LOTE else "/api/v1/ingesta/lote-en-curso/"
        vigente = self.client.get(
            ruta,
            headers={"Authorization": f"ClaveServicio {CLAVE}"},
            name="ingesta: receta vigente",
        ).json()
        self.lote = LOTE or vigente.get("lote") or ""
        minimo, maximo = float(vigente.get("limite_min") or 0), float(vigente.get("limite_max") or 90)
        self.centro, self.semiancho = (minimo + maximo) / 2, (maximo - minimo) / 2

    @task
    def enviar_resultado(self):
        momento = datetime.now().astimezone().replace(microsecond=0) - timedelta(seconds=random.randint(0, 30))  # noqa: S311
        angulo = (random.gauss(self.centro, self.semiancho * 0.4)) % 360  # noqa: S311
        self.client.post(
            "/api/v1/ingesta/inspecciones/",
            json={
                "numero_gatillo": next(gatillos),
                "fecha_hora": momento.isoformat(),
                "codigo_lote": self.lote,
                "angulo_salida": f"{angulo:.2f}",
                "confianza_angulo": "alta",
                "confianza_salida": "alta",
                "metricas": {"simulado": True, "origen": "locust"},
            },
            headers={"Authorization": f"ClaveServicio {CLAVE}"},
            name="ingesta: registrar resultado",
        )


class UsuarioConSesion(HttpUser):
    abstract = True

    def on_start(self):
        csrf = self.client.get("/api/v1/auth/csrf/", name="auth: csrf").json()["csrf"]
        respuesta = self.client.post(
            "/api/v1/auth/inicio-sesion/",
            json={"username": USUARIO, "password": CLAVE_USUARIO},
            headers={"X-CSRFToken": csrf},
            name="auth: inicio de sesión",
        )
        self.csrf = respuesta.json().get("csrf", csrf)


class PantallaPlanta(UsuarioConSesion):
    wait_time = constant(5)
    weight = 3

    @task
    def vigente(self):
        self.client.get("/api/v1/monitoreo/vigente/", name="planta: resultado vigente")


class Supervisor(UsuarioConSesion):
    wait_time = between(2, 6)
    weight = 1

    @task(3)
    def historico_filtrado(self):
        estados = random.choice([["RECHAZADO"], ["APROBADO", "RECHAZADO"], []])  # noqa: S311
        self.client.get(
            "/api/v1/inspecciones/",
            params={"desde": (datetime.now() - timedelta(days=30)).date().isoformat(), "estado": estados},
            name="histórico: filtros combinados",
        )

    @task(1)
    def indicadores(self):
        self.client.get("/api/v1/indicadores/", name="indicadores: últimos 7 días")
