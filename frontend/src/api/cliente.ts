/**
 * Cliente HTTP único de la aplicación.
 *
 * - La sesión viaja en una cookie HttpOnly que JavaScript no puede leer.
 * - El token CSRF se pide al backend y se guarda solo en memoria (nunca en
 *   localStorage), y se envía en la cabecera X-CSRFToken en cada escritura.
 * - Todo error se convierte en ErrorApi con el mensaje literal del backend.
 */

const BASE = "/api/v1";
const METODOS_SEGUROS = new Set(["GET", "HEAD", "OPTIONS"]);

let tokenCsrf: string | null = null;
let alExpirarSesion: (() => void) | null = null;

export class ErrorApi extends Error {
  constructor(
    public readonly estado: number,
    public readonly codigo: string,
    mensaje: string,
    public readonly errores: Record<string, string[]> = {},
  ) {
    super(mensaje);
    this.name = "ErrorApi";
  }

  /** Primer mensaje asociado a un campo del formulario, si existe. */
  campo(nombre: string): string | undefined {
    return this.errores[nombre]?.[0];
  }
}

export function registrarExpiracionSesion(manejador: () => void) {
  alExpirarSesion = manejador;
}

export function fijarTokenCsrf(token: string | null) {
  tokenCsrf = token;
}

async function obtenerCsrf(): Promise<string> {
  if (tokenCsrf) return tokenCsrf;
  const respuesta = await fetch(`${BASE}/auth/csrf/`, { credentials: "same-origin" });
  const datos = (await respuesta.json()) as { csrf: string };
  tokenCsrf = datos.csrf;
  return tokenCsrf;
}

type Parametros = Record<string, string | number | boolean | string[] | undefined | null>;

export function construirConsulta(parametros?: Parametros): string {
  if (!parametros) return "";
  const consulta = new URLSearchParams();
  for (const [clave, valor] of Object.entries(parametros)) {
    if (valor === undefined || valor === null || valor === "") continue;
    if (Array.isArray(valor)) valor.forEach((v) => consulta.append(clave, v));
    else consulta.append(clave, String(valor));
  }
  const texto = consulta.toString();
  return texto ? `?${texto}` : "";
}

interface Opciones {
  metodo?: string;
  cuerpo?: unknown;
  parametros?: Parametros;
  senal?: AbortSignal;
  /** Consulta que la aplicación hace sola (refresco periódico): no cuenta como actividad de la persona. */
  automatica?: boolean;
}

interface OpcionesEnvio extends Opciones {
  /** Ya se renovó el token CSRF para esta solicitud: si vuelve a fallar, no se insiste. */
  reintento?: boolean;
}

async function convertirError(respuesta: Response): Promise<ErrorApi> {
  let datos: { detalle?: string; codigo?: string; errores?: Record<string, string[]> } = {};
  try {
    datos = await respuesta.json();
  } catch {
    /* respuesta sin cuerpo JSON */
  }
  const mensaje =
    datos.detalle ??
    (respuesta.status >= 500
      ? "El servidor no pudo completar la operación. Intente nuevamente."
      : "No se pudo completar la operación.");
  return new ErrorApi(respuesta.status, datos.codigo ?? "error", mensaje, datos.errores ?? {});
}

async function enviar(ruta: string, opciones: OpcionesEnvio = {}): Promise<Response> {
  const { metodo = "GET", cuerpo, parametros, senal, automatica, reintento } = opciones;
  const cabeceras: Record<string, string> = { Accept: "application/json" };
  if (automatica) cabeceras["X-Consulta-Automatica"] = "1";
  if (!METODOS_SEGUROS.has(metodo)) cabeceras["X-CSRFToken"] = await obtenerCsrf();
  if (cuerpo !== undefined) cabeceras["Content-Type"] = "application/json";

  let respuesta: Response;
  try {
    respuesta = await fetch(`${BASE}${ruta}${construirConsulta(parametros)}`, {
      method: metodo,
      headers: cabeceras,
      body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
      credentials: "same-origin",
      signal: senal,
    });
  } catch (error) {
    if ((error as Error).name === "AbortError") throw error;
    throw new ErrorApi(0, "sin_conexion", "Sin conexión con el servidor.");
  }

  if (respuesta.status === 401 && ruta !== "/auth/inicio-sesion/") {
    tokenCsrf = null;
    alExpirarSesion?.();
  }
  if (respuesta.status === 403 && (await esRechazoCsrf(respuesta.clone()))) {
    // El token rotó (por ejemplo, tras iniciar sesión en otra pestaña): se renueva una sola vez.
    tokenCsrf = null;
    if (!METODOS_SEGUROS.has(metodo) && !reintento) return enviar(ruta, { ...opciones, reintento: true });
  }
  if (!respuesta.ok) throw await convertirError(respuesta);
  return respuesta;
}

async function esRechazoCsrf(respuesta: Response): Promise<boolean> {
  try {
    const datos = await respuesta.json();
    return typeof datos.detalle === "string" && datos.detalle.includes("CSRF");
  } catch {
    return false;
  }
}

export async function api<T>(ruta: string, opciones?: Opciones): Promise<T> {
  const respuesta = await enviar(ruta, opciones);
  if (respuesta.status === 204) return undefined as T;
  return (await respuesta.json()) as T;
}

/** Descarga un archivo (CSV) respetando la sesión, sin abrir enlaces con datos en la URL. */
export async function descargar(ruta: string, parametros?: Parametros): Promise<void> {
  const respuesta = await enviar(ruta, { parametros });
  const disposicion = respuesta.headers.get("Content-Disposition") ?? "";
  const nombre = /filename="([^"]+)"/.exec(disposicion)?.[1] ?? "exportacion.csv";
  const url = URL.createObjectURL(await respuesta.blob());
  const enlace = document.createElement("a");
  enlace.href = url;
  enlace.download = nombre;
  enlace.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
