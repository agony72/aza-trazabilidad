import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import type { PuntoTendencia, Vigente } from "../api/tipos";
import { montar, simularApi } from "../pruebas/montar";
import { Planta } from "./Planta";

function batch(id: number, gatillo: number): PuntoTendencia {
  return {
    id, fecha_hora: "2026-11-18T23:42:00-03:00", numero_gatillo: gatillo, lote: "L-2610-011", receta: "SAE 1008 5,5 mm",
    angulo_salida: 45, limite_min_aplicado: 5, limite_max_aplicado: 85, estado: "APROBADO", estado_texto: "Aprobado",
  };
}

function vigente(ultimo: PuntoTendencia): Vigente {
  return {
    hora_servidor: "2026-11-18T23:42:05-03:00", receta: "SAE 1008 5,5 mm", lote: "L-2610-011", lote_en_curso: null,
    bandas: { version: 2, limite_min: 5, limite_max: 85 }, ultimo, tendencia: [ultimo], cantidad_tendencia: 1, mensaje: null,
    rechazos_consecutivos: 0, alerta_rechazos: false, umbral_rechazos: 3, eventos_activos: [], equipos: [],
  };
}

describe("observación en la pantalla de planta", () => {
  afterEach(() => vi.restoreAllMocks());

  it("queda en el batch que estaba a la vista aunque llegue uno nuevo mientras se escribe", async () => {
    let ultimo = batch(1, 100);
    const llamadas = simularApi(["resultado_vigente", "registrar_observacion"], (ruta) => {
      if (ruta === "/monitoreo/vigente/") return vigente(ultimo);
      if (ruta === "/monitoreo/turno/") {
        return { turno: "C", desde: "2026-11-18T23:00:00-03:00", total: 0, aprobados: 0, rechazados: 0, no_concluyentes: 0, sin_receta: 0, resultados: [] };
      }
      return { id: 9, autor: "Persona de prueba", fecha_hora: "2026-11-18T23:43:00-03:00", texto: "ok" };
    });
    const cliente = montar(<Planta />, "/planta");

    await userEvent.click(await screen.findByRole("button", { name: /Registrar observación/ }));
    const dialogo = await screen.findByRole("dialog");
    expect(within(dialogo).getByText("Observación sobre el gatillo 100")).toBeInTheDocument();

    // Llega el batch siguiente mientras el diálogo está abierto.
    ultimo = batch(2, 101);
    await cliente.refetchQueries({ queryKey: ["vigente"] });
    await waitFor(() => expect(screen.queryAllByText("101").length).toBeGreaterThan(0));
    expect(within(dialogo).getByText("Observación sobre el gatillo 100")).toBeInTheDocument();

    await userEvent.type(within(dialogo).getByLabelText("Observación"), "Rollo con óxido superficial");
    await userEvent.click(within(dialogo).getByRole("button", { name: "Registrar observación" }));
    await waitFor(() =>
      expect(llamadas.find((l) => l.metodo === "POST")?.ruta).toBe("/inspecciones/1/observaciones/"),
    );
  });
});
