import {
  BookLock,
  Cpu,
  FileSearch,
  FlaskConical,
  Gauge,
  History,
  LayoutDashboard,
  Layers,
  Siren,
  Users,
  type LucideIcon,
} from "lucide-react";

import type { Capacidad, CodigoRol } from "../api/tipos";

export interface EntradaMenu {
  ruta: string;
  etiqueta: string;
  icono: LucideIcon;
  capacidad: Capacidad;
  grupo: "Operación" | "Análisis" | "Configuración";
}

/**
 * Cada entrada declara la capacidad que exige: el menú muestra solo lo que el
 * perfil puede usar. La autorización real la aplica siempre el backend.
 */
export const MENU: EntradaMenu[] = [
  { ruta: "/planta", etiqueta: "Planta", icono: Gauge, capacidad: "resultado_vigente", grupo: "Operación" },
  { ruta: "/resumen", etiqueta: "Resumen", icono: LayoutDashboard, capacidad: "indicadores", grupo: "Análisis" },
  { ruta: "/historico", etiqueta: "Histórico", icono: History, capacidad: "historico", grupo: "Análisis" },
  { ruta: "/expediente", etiqueta: "Expedientes", icono: FileSearch, capacidad: "expediente_lote", grupo: "Análisis" },
  { ruta: "/auditoria", etiqueta: "Bitácora", icono: BookLock, capacidad: "bitacora_auditoria", grupo: "Análisis" },
  { ruta: "/configuracion/recetas", etiqueta: "Recetas", icono: FlaskConical, capacidad: "consultar_recetas", grupo: "Configuración" },
  { ruta: "/configuracion/lotes", etiqueta: "Lotes", icono: Layers, capacidad: "consultar_lotes", grupo: "Configuración" },
  { ruta: "/configuracion/usuarios", etiqueta: "Usuarios", icono: Users, capacidad: "administrar_usuarios", grupo: "Configuración" },
  { ruta: "/configuracion/alarmas", etiqueta: "Alarmas", icono: Siren, capacidad: "configurar_alarmas", grupo: "Configuración" },
  { ruta: "/configuracion/equipos", etiqueta: "Equipos de captura", icono: Cpu, capacidad: "administrar_equipos", grupo: "Configuración" },
];

/** Pantalla de inicio de cada perfil: lo primero que necesita ver. */
export const INICIO_POR_ROL: Record<CodigoRol, string> = {
  OPERADOR: "/planta",
  SUPERVISOR: "/resumen",
  ADMINISTRADOR: "/resumen",
};

export function tituloDeRuta(ruta: string): string {
  if (ruta.startsWith("/inspecciones/")) return "Detalle de inspección";
  return MENU.find((e) => ruta.startsWith(e.ruta))?.etiqueta ?? "";
}
