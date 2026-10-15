import type { PuntoTendencia } from "../api/tipos";
import { formatearNumero } from "./formato";

/** Explica el veredicto en una frase: cuánto se alejó el ángulo de la tolerancia. */
export function explicarResultado(p: Pick<PuntoTendencia, "estado" | "angulo_salida" | "limite_min_aplicado" | "limite_max_aplicado">): string {
  if (p.angulo_salida === null) return "La cámara no logró medir el ángulo de este batch: no se evalúa.";
  if (p.estado === "NO_CONCLUYENTE") return "La cámara informó baja confianza: no se evalúa.";
  if (p.estado === "SIN_RECETA" || p.limite_min_aplicado === null || p.limite_max_aplicado === null) {
    return "Sin receta vigente: el resultado queda sin evaluar.";
  }
  if (p.estado === "APROBADO") return "Dentro de la tolerancia.";
  // El plato es circular: se mide la distancia al límite más cercano dando la vuelta si hace falta.
  const sobre = (p.angulo_salida - p.limite_max_aplicado + 360) % 360;
  const bajo = (p.limite_min_aplicado - p.angulo_salida + 360) % 360;
  return bajo < sobre
    ? `${formatearNumero(bajo, 1)}° bajo el mínimo de ${formatearNumero(p.limite_min_aplicado, 0)}°.`
    : `${formatearNumero(sobre, 1)}° sobre el máximo de ${formatearNumero(p.limite_max_aplicado, 0)}°.`;
}
