import { api, construirConsulta, ErrorApi } from "../api/cliente";
import { faltasClave } from "./clave";
import { textoEstado } from "./estados";
import { formatearAngulo, formatearFechaHora, formatearPorcentaje, hace } from "./formato";
import { explicarResultado } from "./resultado";

describe("formatos en convención chilena", () => {
  it("usa coma decimal y símbolo de grado", () => {
    expect(formatearAngulo(182.456)).toBe("182,46°");
    expect(formatearPorcentaje(92.5)).toBe("92,5 %");
    expect(formatearAngulo(null)).toBe("—");
  });

  it("muestra la hora de Chile continental sin coma", () => {
    // 15:30 UTC = 12:30 en Chile (UTC-3 en octubre)
    expect(formatearFechaHora("2026-10-12T15:30:05Z")).toBe("12-10-2026 12:30:05");
  });

  it("expresa tiempos relativos", () => {
    const ahora = new Date("2026-10-12T12:00:00Z");
    expect(hace("2026-10-12T11:59:30Z", ahora)).toBe("hace 30 s");
    expect(hace("2026-10-12T11:30:00Z", ahora)).toBe("hace 30 min");
    expect(hace(null, ahora)).toBe("sin registro");
  });
});

describe("política de claves", () => {
  it.each([
    ["1234", "No se admiten claves numéricas de cuatro dígitos."],
    ["Corta#1", "La clave debe tener al menos 12 caracteres."],
    ["sinmayusculas#2026", "La clave debe incluir al menos una letra mayúscula."],
    ["SinEspecial2026x", "La clave debe incluir al menos un carácter especial."],
  ])("rechaza %s indicando qué falta", (clave, mensaje) => {
    expect(faltasClave(clave)).toContain(mensaje);
  });

  it("acepta una clave que cumple todas las condiciones", () => {
    expect(faltasClave("Clave-Segura#2026")).toEqual([]);
  });
});

describe("estados de inspección", () => {
  it("tiene un texto para cada estado", () => {
    expect(textoEstado("APROBADO")).toBe("Aprobado");
    expect(textoEstado("NO_CONCLUYENTE")).toBe("No concluyente");
  });
});

describe("consultas automáticas", () => {
  it("se marcan para que no mantengan viva una sesión sin uso", async () => {
    const espia = vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response("[]", { status: 200 }));
    await api("/monitoreo/equipos/", { automatica: true });
    await api("/monitoreo/vigente/");
    const cabeceras = espia.mock.calls.map((llamada) => (llamada[1]?.headers ?? {}) as Record<string, string>);
    expect(cabeceras[0]?.["X-Consulta-Automatica"]).toBe("1");
    expect(cabeceras[1]?.["X-Consulta-Automatica"]).toBeUndefined();
    espia.mockRestore();
  });
});

describe("cliente de la API", () => {
  it("arma la consulta omitiendo vacíos y repitiendo listas", () => {
    expect(construirConsulta({ lote: "L-1", receta: "", estado: ["APROBADO", "RECHAZADO"], turno: undefined })).toBe(
      "?lote=L-1&estado=APROBADO&estado=RECHAZADO",
    );
    expect(construirConsulta({})).toBe("");
  });

  it("codifica caracteres especiales en vez de concatenarlos", () => {
    expect(construirConsulta({ lote: "a&b=c" })).toBe("?lote=a%26b%3Dc");
  });

  it("expone el primer error de cada campo", () => {
    const error = new ErrorApi(400, "validacion", "Error", { password: ["Falta un número", "Otro"] });
    expect(error.campo("password")).toBe("Falta un número");
    expect(error.campo("username")).toBeUndefined();
  });
});

describe("explicación del veredicto (plato circular)", () => {
  const rechazo = (angulo_salida: number, limite_min_aplicado: number, limite_max_aplicado: number) =>
    explicarResultado({ estado: "RECHAZADO", angulo_salida, limite_min_aplicado, limite_max_aplicado });

  it("mide cuánto pasó del máximo", () => {
    expect(rechazo(95, 0, 90)).toBe("5,0° sobre el máximo de 90°.");
  });

  it("da la vuelta por 0° en vez de medir 265° sobre el máximo", () => {
    expect(rechazo(355, 0, 90)).toBe("5,0° bajo el mínimo de 0°.");
  });

  it("explica un batch sin medición en vez de mostrar un ángulo", () => {
    expect(
      explicarResultado({ estado: "NO_CONCLUYENTE", angulo_salida: null, limite_min_aplicado: 0, limite_max_aplicado: 90 }),
    ).toBe("La cámara no logró medir el ángulo de este batch: no se evalúa.");
  });

  it("no inventa una desviación cuando la cámara no fue concluyente", () => {
    expect(
      explicarResultado({ estado: "NO_CONCLUYENTE", angulo_salida: 200, limite_min_aplicado: 0, limite_max_aplicado: 90 }),
    ).toBe("La cámara informó baja confianza: no se evalúa.");
  });
});
