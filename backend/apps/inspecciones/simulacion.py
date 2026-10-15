"""
Generador de resultados con la misma estructura que el sistema de captura.

Produce el metricas.json con los mismos campos que escribe APP-AZA en cada
carpeta Trigger_*. Los valores son simulados: no corresponden a mediciones
reales de Aceros AZA.
"""

import io
import math
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from PIL import Image, ImageDraw


@dataclass
class EstadoSimulador:
    """Paseo aleatorio del ángulo: imita la deriva lenta del proceso entre batches."""

    centro: float
    semiancho: float
    desvio: float = 0.0
    gatillo: int = 1
    semilla: int | None = None
    _azar: random.Random = field(init=False, repr=False)

    def __post_init__(self):
        self._azar = random.Random(self.semilla)

    def siguiente_angulo(self) -> float:
        azar = self._azar
        # La deriva vuelve lentamente al centro, con saltos ocasionales.
        self.desvio = 0.82 * self.desvio + azar.gauss(0, self.semiancho * 0.2)
        if azar.random() < 0.035:
            self.desvio += azar.choice([-1, 1]) * self.semiancho * azar.uniform(0.9, 1.6)
        angulo = self.centro + self.desvio + azar.gauss(0, self.semiancho * 0.12)
        # El plato es circular: un ángulo de -5° es 355°.
        return angulo % 360.0

    def sin_medicion(self) -> bool:
        """Cerca del 1 % de las ráfagas la cámara no detecta la salida ni el plato."""
        return self._azar.random() < 0.01

    def confianza(self) -> tuple[str, str]:
        tirada = self._azar.random()
        if tirada < 0.025:
            return "baja", "alta"
        if tirada < 0.04:
            return "alta", "baja"
        if tirada < 0.15:
            return "media", "alta"
        return "alta", "alta"


def payload(estado: EstadoSimulador, momento: datetime, codigo_lote: str, receta: str, operador: str = "") -> dict:
    angulo = estado.siguiente_angulo()
    confianza_angulo, confianza_salida = estado.confianza()
    medido = not estado.sin_medicion()
    azar = estado._azar
    total_frames = azar.randint(126, 134)
    primer_cuadro = azar.randint(8, 30)
    cuadro_angulo = primer_cuadro + azar.randint(2, 12)
    radio = round(azar.uniform(410, 430), 1)
    marca = momento.strftime("%Y%m%d_%H%M%S")
    numero = estado.gatillo
    estado.gatillo += 1
    angulo_redondeado = Decimal(str(angulo)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if not medido:
        confianza_angulo, confianza_salida = "SIN_CIRCULO", "NO DETECTADO"
    return {
        "numero_gatillo": numero,
        "fecha_hora": momento.isoformat(),
        "codigo_lote": codigo_lote,
        "receta": receta,
        "angulo_salida": str(angulo_redondeado) if medido else None,
        "confianza_angulo": confianza_angulo,
        "confianza_salida": confianza_salida,
        "total_frames": total_frames,
        "frame_angulo": cuadro_angulo if medido else None,
        "operador": operador,
        "metricas": {
            "total_frames": total_frames,
            "scene": azar.choice(["oscura", "mixta"]),
            "mean_background": round(azar.uniform(18, 32), 2),
            "first_exit_frame": primer_cuadro if medido else None,
            "exit_confidence": confianza_salida,
            "circle_cx": round(azar.uniform(630, 650), 1) if medido else None,
            "circle_cy": round(azar.uniform(500, 520), 1) if medido else None,
            "circle_radius": radio if medido else None,
            "circle_method": azar.choice(["hough", "hough+kmeans"]) if medido else None,
            "circle_support_frames": azar.randint(6, 20) if medido else 0,
            "angle_frame": cuadro_angulo if medido else None,
            "exit_angle_deg": float(angulo_redondeado) if medido else None,
            "angle_confidence": confianza_angulo,
            "diagnostic_path": (
                f"RESULTADOS_ANALISIS_SALIDA_ROLLO/{momento:%Y-%m-%d}/Trigger_{numero:04d}_{marca}/"
                "resultado_analisis.png"
            ),
        },
    }


def imagen_diagnostica(angulo: float, limite_min: float | None, limite_max: float | None) -> bytes:
    """Imagen diagnóstica simulada: plato, sector de tolerancia y dirección de salida."""
    ancho, alto = 640, 480
    imagen = Image.new("RGB", (ancho, alto), (14, 16, 20))
    dibujo = ImageDraw.Draw(imagen)
    cx, cy, r = ancho // 2, alto // 2 + 10, 180
    dibujo.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(90, 96, 108), width=3)
    # Misma convención que el sistema de captura y el dial: 0° arriba y sentido
    # horario. Pillow mide desde las 3 en punto en sentido horario, de ahí el -90.
    if limite_min is not None and limite_max is not None:
        dibujo.pieslice([cx - r, cy - r, cx + r, cy + r], start=limite_min - 90, end=limite_max - 90, fill=(30, 70, 50))
    rad = math.radians(angulo)
    x, y = cx + r * math.sin(rad), cy - r * math.cos(rad)
    dibujo.line([cx, cy, x, y], fill=(255, 140, 40), width=5)
    dibujo.ellipse([x - 14, y - 14, x + 14, y + 14], fill=(255, 190, 80))
    dibujo.text((16, 14), f"Angulo de salida: {angulo:.2f} grados", fill=(230, 232, 236))
    dibujo.text((16, 34), "Imagen diagnostica SIMULADA", fill=(150, 156, 166))
    salida = io.BytesIO()
    imagen.save(salida, format="PNG")
    return salida.getvalue()


def momentos(desde: datetime, cantidad: int, minutos_promedio: float, semilla: int | None = None):
    """Marcas de tiempo crecientes con separación irregular entre batches."""
    azar = random.Random(semilla)
    actual = desde
    for _ in range(cantidad):
        actual += timedelta(minutes=max(2.0, azar.gauss(minutos_promedio, minutos_promedio * 0.3)))
        yield actual.replace(microsecond=0)
