import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import type { Receta } from "../../api/tipos";
import { montar, simularApi } from "../../pruebas/montar";
import { Recetas } from "./Recetas";

const RECETA: Receta = {
  id: 1, nombre: "SAE 1008 · 5,5 mm", descripcion: "Alambrón fino", activa: true, creada_en: "2026-10-01T08:00:00-03:00",
  version_vigente: null, total_versiones: 0, versiones: [],
};

function api() {
  return simularApi(["administrar_recetas"], (ruta) => {
    if (ruta === "/recetas/") return { total: 1, pagina: 1, paginas: 1, tamano: 100, resultados: [RECETA] };
    return { ...RECETA, id: 2 };
  });
}

const creaciones = (llamadas: ReturnType<typeof api>) => llamadas.filter((l) => l.metodo === "POST" && l.ruta === "/recetas/");

async function llenarNuevaReceta(minimo: string, maximo: string) {
  await userEvent.click(await screen.findByRole("button", { name: /Nueva receta/ }));
  const dialogo = await screen.findByRole("dialog");
  await userEvent.type(within(dialogo).getByLabelText("Nombre"), "SAE 1018 · 6,5 mm");
  if (minimo) await userEvent.type(within(dialogo).getByLabelText("Límite mínimo (°)"), minimo);
  if (maximo) await userEvent.type(within(dialogo).getByLabelText("Límite máximo (°)"), maximo);
  await userEvent.click(within(dialogo).getByRole("button", { name: "Crear receta" }));
  return dialogo;
}

describe("nueva receta", () => {
  afterEach(() => vi.restoreAllMocks());

  it.each([
    ["   ", "190", "Ingrese ambos límites en grados"],
    ["190", "170", "El límite mínimo debe ser menor que el máximo"],
    ["180", "180", "El límite mínimo debe ser menor que el máximo"],
    ["170", "400", "Los límites deben estar entre 0 y 360 grados"],
    ["abc", "190", "Ingrese ambos límites en grados"],
  ])("con mínimo %j y máximo %j avisa sin llamar a la API", async (minimo, maximo, mensaje) => {
    const llamadas = api();
    montar(<Recetas />, "/configuracion/recetas");
    const dialogo = await llenarNuevaReceta(minimo, maximo);
    expect(await within(dialogo).findByText(mensaje)).toBeInTheDocument();
    expect(creaciones(llamadas)).toHaveLength(0);
  });

  it("acepta coma decimal y espacios y envía los límites con punto", async () => {
    const llamadas = api();
    montar(<Recetas />, "/configuracion/recetas");
    await llenarNuevaReceta(" 170,5 ", "190,25");
    await waitFor(() => expect(creaciones(llamadas)).toHaveLength(1));
    expect(creaciones(llamadas)[0]?.cuerpo).toMatchObject({ nombre: "SAE 1018 · 6,5 mm", limite_min: "170.5", limite_max: "190.25" });
  });

  it("sin nombre no se crea", async () => {
    const llamadas = api();
    montar(<Recetas />, "/configuracion/recetas");
    await userEvent.click(await screen.findByRole("button", { name: /Nueva receta/ }));
    const dialogo = await screen.findByRole("dialog");
    await userEvent.click(within(dialogo).getByRole("button", { name: "Crear receta" }));
    expect(await within(dialogo).findByText("Ingrese el nombre de la receta")).toBeInTheDocument();
    expect(creaciones(llamadas)).toHaveLength(0);
  });
});
