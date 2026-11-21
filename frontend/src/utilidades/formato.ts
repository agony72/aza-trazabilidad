/** Formatos en convención chilena: coma decimal y zona horaria de Chile continental. */

const ZONA = "America/Santiago";

const fechaHora = new Intl.DateTimeFormat("es-CL", {
  timeZone: ZONA,
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hour12: false,
});
const fechaCorta = new Intl.DateTimeFormat("es-CL", { timeZone: ZONA, day: "2-digit", month: "2-digit", year: "numeric" });
const hora = new Intl.DateTimeFormat("es-CL", {
  timeZone: ZONA,
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hour12: false,
});
const diaMes = new Intl.DateTimeFormat("es-CL", { timeZone: ZONA, day: "2-digit", month: "short" });

/** "09-10-2026 17:55:41": sin coma, para que no se quiebre en las tablas. */
export function formatearFechaHora(iso?: string | null): string {
  if (!iso) return "—";
  const partes = Object.fromEntries(fechaHora.formatToParts(new Date(iso)).map((p) => [p.type, p.value]));
  return `${partes.day}-${partes.month}-${partes.year} ${partes.hour}:${partes.minute}:${partes.second}`;
}
export const formatearFecha = (iso?: string | null) => (iso ? fechaCorta.format(new Date(iso)) : "—");
export const formatearHora = (iso?: string | null) => (iso ? hora.format(new Date(iso)) : "—");
const horaMinuto = new Intl.DateTimeFormat("es-CL", { timeZone: ZONA, hour: "2-digit", minute: "2-digit", hour12: false });
/** "15:00": para horarios como el inicio de un turno, donde los segundos sobran. */
export const formatearHoraMinuto = (iso?: string | null) => (iso ? horaMinuto.format(new Date(iso)) : "—");
export const formatearDiaMes = (iso: string) => diaMes.format(new Date(`${iso}T12:00:00`));

export function formatearNumero(valor: number | null | undefined, decimales = 2): string {
  if (valor === null || valor === undefined || Number.isNaN(valor)) return "—";
  return valor.toLocaleString("es-CL", { minimumFractionDigits: decimales, maximumFractionDigits: decimales });
}

export const formatearAngulo = (valor: number | null | undefined, decimales = 2) =>
  valor === null || valor === undefined ? "—" : `${formatearNumero(valor, decimales)}°`;

export const formatearPorcentaje = (valor: number | null | undefined) =>
  valor === null || valor === undefined ? "—" : `${formatearNumero(valor, 1)} %`;

export function hace(iso: string | null | undefined, ahora: Date = new Date()): string {
  if (!iso) return "sin registro";
  const segundos = Math.max(0, Math.round((ahora.getTime() - new Date(iso).getTime()) / 1000));
  if (segundos < 60) return `hace ${segundos} s`;
  const minutos = Math.round(segundos / 60);
  if (minutos < 60) return `hace ${minutos} min`;
  const horas = Math.round(minutos / 60);
  if (horas < 48) return `hace ${horas} h`;
  return `hace ${Math.round(horas / 24)} días`;
}

/** Fecha local de hoy en formato AAAA-MM-DD, para los campos de fecha. */
export function hoyIso(desplazamientoDias = 0): string {
  const fecha = new Date();
  fecha.setDate(fecha.getDate() + desplazamientoDias);
  const partes = new Intl.DateTimeFormat("en-CA", { timeZone: ZONA }).format(fecha);
  return partes;
}
