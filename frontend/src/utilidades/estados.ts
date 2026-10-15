import type { Estado } from "../api/tipos";

const TEXTO: Record<Estado, string> = {
  APROBADO: "Aprobado",
  RECHAZADO: "Rechazado",
  SIN_RECETA: "Sin receta",
  NO_CONCLUYENTE: "No concluyente",
};

export const textoEstado = (estado: Estado) => TEXTO[estado];

/** Color de cada estado: solo para estados, y siempre acompañado de texto o forma. */
export const COLOR_ESTADO: Record<Estado, string> = {
  APROBADO: "var(--ok)",
  RECHAZADO: "var(--mal)",
  SIN_RECETA: "var(--neutro)",
  NO_CONCLUYENTE: "var(--aviso)",
};
