import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import type { Expediente as DatosExpediente } from "../api/tipos";
import { montar, simularApi } from "../pruebas/montar";
import { Expediente } from "./Expediente";

const EXPEDIENTE: DatosExpediente = {
  lote: {
    codigo: "L-2026-001", receta: "SAE 1008 · 5,5 mm", fecha_inicio: "2026-11-18T07:00:00-03:00", fecha_termino: null,
    en_curso: true, observacion: "", total: 0, aprobadas: 0, rechazadas: 0, sin_receta: 0, no_concluyentes: 0,
  },
  inspecciones: [],
};

function api(impresion: () => unknown) {
  return simularApi(["consultar_lotes", "exportar"], (ruta) => {
    if (ruta === "/expedientes/L-2026-001/") return EXPEDIENTE;
    if (ruta === "/expedientes/L-2026-001/impresion/") return impresion();
    return {};
  });
}

describe("imprimir el expediente", () => {
  afterEach(() => vi.restoreAllMocks());

  it("registra la impresión en la bitácora y luego abre el diálogo de impresión", async () => {
    const imprimir = vi.spyOn(window, "print").mockImplementation(() => undefined);
    const llamadas = api(() => ({}));
    montar(<Expediente />, "/expediente/L-2026-001", "/expediente/:codigo");
    await userEvent.click(await screen.findByRole("button", { name: /Imprimir/ }));
    await waitFor(() => expect(imprimir).toHaveBeenCalledOnce());
    expect(llamadas.some((l) => l.metodo === "POST" && l.ruta === "/expedientes/L-2026-001/impresion/")).toBe(true);
  });

  it("si no se puede registrar, avisa y no imprime", async () => {
    const imprimir = vi.spyOn(window, "print").mockImplementation(() => undefined);
    api(() => new Response(JSON.stringify({ detalle: "No tiene permiso para realizar esta acción." }), { status: 403 }));
    montar(<Expediente />, "/expediente/L-2026-001", "/expediente/:codigo");
    await userEvent.click(await screen.findByRole("button", { name: /Imprimir/ }));
    expect(await screen.findByText("No tiene permiso para realizar esta acción.")).toBeInTheDocument();
    expect(imprimir).not.toHaveBeenCalled();
  });
});
