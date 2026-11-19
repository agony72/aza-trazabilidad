import { screen } from "@testing-library/react";

import { montar, simularApi } from "../pruebas/montar";
import { Historico } from "./Historico";

const VACIA = { total: 0, pagina: 1, paginas: 1, tamano: 20, resultados: [] };
const CATALOGOS = { recetas: [{ id: 1, nombre: "SAE 1008 5,5 mm" }], turnos: ["A", "B", "C"] };
const responder = (ruta: string) => (ruta === "/catalogos/" ? CATALOGOS : VACIA);

describe("histórico con un rango de fechas inválido", () => {
  afterEach(() => vi.restoreAllMocks());

  it("avisa que el rango no es válido y no consulta el histórico", async () => {
    const llamadas = simularApi(["historico", "exportar"], responder);
    montar(<Historico />, "/historico?desde=2026-11-18&hasta=2026-11-01");
    expect(await screen.findByText("El rango de fechas no es válido")).toBeInTheDocument();
    expect(screen.getByText("La fecha de inicio no puede ser posterior a la de término")).toBeInTheDocument();
    expect(llamadas.filter((l) => l.ruta.startsWith("/inspecciones/"))).toHaveLength(0);
  });

  it("con un rango válido consulta con los filtros de la URL", async () => {
    const llamadas = simularApi(["historico", "exportar"], responder);
    montar(<Historico />, "/historico?desde=2026-11-01&hasta=2026-11-18&estado=RECHAZADO");
    expect(await screen.findByText("No hay inspecciones que cumplan los filtros seleccionados")).toBeInTheDocument();
    const consulta = llamadas.find((l) => l.ruta.startsWith("/inspecciones/"));
    expect(consulta?.ruta).toContain("desde=2026-11-01");
    expect(consulta?.ruta).toContain("estado=RECHAZADO");
  });
});
