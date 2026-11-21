import { api, ErrorApi, fijarTokenCsrf, registrarExpiracionSesion } from "./cliente";

function respuesta(estado: number, cuerpo?: unknown) {
  return new Response(cuerpo === undefined ? null : JSON.stringify(cuerpo), {
    status: estado,
    headers: { "Content-Type": "application/json" },
  });
}

const RECHAZO_CSRF = { detalle: "CSRF Failed: CSRF token missing." };

/** Simula fetch con una lista de respuestas en orden; guarda la ruta y las cabeceras de cada llamada. */
function simular(...respuestas: Response[]) {
  const llamadas: { ruta: string; cabeceras: Record<string, string> }[] = [];
  vi.spyOn(globalThis, "fetch").mockImplementation((entrada, opciones) => {
    const ruta = String(entrada);
    llamadas.push({ ruta, cabeceras: (opciones?.headers ?? {}) as Record<string, string> });
    if (ruta.endsWith("/auth/csrf/")) return Promise.resolve(respuesta(200, { csrf: `token-${llamadas.length}` }));
    return Promise.resolve(respuestas.shift() ?? respuesta(500));
  });
  return llamadas;
}

describe("cliente de la API", () => {
  beforeEach(() => fijarTokenCsrf(null));
  afterEach(() => vi.restoreAllMocks());

  it("si el token CSRF rotó, lo renueva y repite la escritura una vez", async () => {
    const llamadas = simular(respuesta(403, RECHAZO_CSRF), respuesta(200, { listo: true }));
    await expect(api("/lotes/", { metodo: "POST", cuerpo: {} })).resolves.toEqual({ listo: true });
    expect(llamadas.map((l) => l.ruta)).toEqual(["/api/v1/auth/csrf/", "/api/v1/lotes/", "/api/v1/auth/csrf/", "/api/v1/lotes/"]);
  });

  it("si el rechazo CSRF se repite, no insiste y devuelve el error", async () => {
    const llamadas = simular(respuesta(403, RECHAZO_CSRF), respuesta(403, RECHAZO_CSRF), respuesta(403, RECHAZO_CSRF));
    await expect(api("/lotes/", { metodo: "POST", cuerpo: {} })).rejects.toMatchObject({ estado: 403 });
    expect(llamadas.filter((l) => l.ruta === "/api/v1/lotes/")).toHaveLength(2);
  });

  it("el reintento conserva la marca de consulta automática", async () => {
    const llamadas = simular(respuesta(403, RECHAZO_CSRF), respuesta(204));
    await api("/ingesta/", { metodo: "POST", automatica: true });
    const escrituras = llamadas.filter((l) => l.ruta === "/api/v1/ingesta/");
    expect(escrituras.map((l) => l.cabeceras["X-Consulta-Automatica"])).toEqual(["1", "1"]);
  });

  it("una lectura rechazada por CSRF no se repite", async () => {
    const llamadas = simular(respuesta(403, RECHAZO_CSRF));
    await expect(api("/lotes/")).rejects.toBeInstanceOf(ErrorApi);
    expect(llamadas).toHaveLength(1);
  });

  it("un 403 por permisos no se confunde con CSRF", async () => {
    const llamadas = simular(respuesta(403, { detalle: "No tiene permiso para realizar esta acción." }));
    await expect(api("/lotes/", { metodo: "POST", cuerpo: {} })).rejects.toThrow("No tiene permiso");
    expect(llamadas.filter((l) => l.ruta === "/api/v1/lotes/")).toHaveLength(1);
  });

  it("un 401 avisa que la sesión expiró", async () => {
    const alExpirar = vi.fn();
    registrarExpiracionSesion(alExpirar);
    simular(respuesta(401, { detalle: "Sesión expirada" }));
    await expect(api("/lotes/")).rejects.toThrow("Sesión expirada");
    expect(alExpirar).toHaveBeenCalledOnce();
  });

  it("sin conexión entrega un error claro", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(api("/lotes/")).rejects.toMatchObject({ codigo: "sin_conexion", message: "Sin conexión con el servidor." });
  });

  it("un error 500 sin cuerpo JSON muestra un mensaje genérico", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("<html>", { status: 502 }));
    await expect(api("/lotes/")).rejects.toThrow("El servidor no pudo completar la operación. Intente nuevamente.");
  });
});
