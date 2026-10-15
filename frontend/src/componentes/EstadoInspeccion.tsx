import { CircleCheck, CircleHelp, CircleMinus, CircleX } from "lucide-react";

import type { Estado } from "../api/tipos";
import { textoEstado } from "../utilidades/estados";

const ICONO = {
  APROBADO: CircleCheck,
  RECHAZADO: CircleX,
  SIN_RECETA: CircleMinus,
  NO_CONCLUYENTE: CircleHelp,
} as const;

/** El estado se comunica siempre con color, ícono y texto a la vez, nunca solo con color. */
export function EstadoInspeccion({ estado, grande = false }: { estado: Estado; grande?: boolean }) {
  const Icono = ICONO[estado];
  return (
    <span className={`estado estado--${estado}${grande ? " estado--grande" : ""}`}>
      <Icono size={grande ? 16 : 13} strokeWidth={2.25} aria-hidden="true" />
      {textoEstado(estado)}
    </span>
  );
}
