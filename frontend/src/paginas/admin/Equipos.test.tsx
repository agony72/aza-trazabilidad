import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import type { EquipoCaptura } from "../../api/tipos";
import { montar, simularApi } from "../../pruebas/montar";
import { Equipos } from "./Equipos";

const CLAVE = "aza_a1b2c3d4e5f6_secreto-de-prueba";

function equipo(id: number, nombre: string, tieneClave: boolean): EquipoCaptura {
  return {
    id, nombre, descripcion: "", activo: true, tiene_clave: tieneClave, prefijo_clave: tieneClave ? "a1b2c3d4e5f6" : null,
    clave_emitida_en: null, revocado_en: null, ultimo_contacto: null, ultimo_resultado: null, pendientes_envio: 0,
    capacidad_cola: null, porcentaje_cola: null, version_agente: "", creado_en: "2026-11-01T10:00:00-03:00",
  };
}

function api() {
  return simularApi(["administrar_equipos"], (ruta) => {
    if (ruta === "/equipos/") {
      const lista = [equipo(1, "PC línea 1", true), equipo(2, "PC línea 2", false)];
      return { total: 2, pagina: 1, paginas: 1, tamano: 25, resultados: lista };
    }
    return { ...equipo(1, "PC línea 1", true), clave: CLAVE };
  });
}

const posts = (llamadas: ReturnType<typeof api>) => llamadas.filter((l) => l.metodo === "POST" && l.ruta !== "/auth/csrf/");

describe("claves de los equipos de captura", () => {
  afterEach(() => vi.restoreAllMocks());

  it("emitir la primera clave no pide confirmación y la muestra una vez", async () => {
    const llamadas = api();
    montar(<Equipos />, "/configuracion/equipos");
    await userEvent.click(await screen.findByRole("button", { name: /Emitir clave/ }));
    const dialogo = await screen.findByRole("dialog");
    expect(within(dialogo).getByText(CLAVE)).toBeInTheDocument();
    expect(posts(llamadas).map((l) => l.ruta)).toEqual(["/equipos/2/emitir-clave/"]);
  });

  it("rotar una clave activa pide confirmación antes de cortar la conexión", async () => {
    const llamadas = api();
    montar(<Equipos />, "/configuracion/equipos");
    await userEvent.click(await screen.findByRole("button", { name: /Rotar clave/ }));
    const dialogo = await screen.findByRole("dialog");
    expect(within(dialogo).getByText("Rotar la clave de PC línea 1")).toBeInTheDocument();
    expect(posts(llamadas)).toHaveLength(0);

    await userEvent.click(within(dialogo).getByRole("button", { name: "Rotar clave" }));
    await waitFor(() => expect(posts(llamadas).map((l) => l.ruta)).toEqual(["/equipos/1/emitir-clave/"]));
    expect(await screen.findByText(CLAVE)).toBeInTheDocument();
  });

  it("cancelar la rotación no toca la clave", async () => {
    const llamadas = api();
    montar(<Equipos />, "/configuracion/equipos");
    await userEvent.click(await screen.findByRole("button", { name: /Rotar clave/ }));
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Cancelar" }));
    expect(posts(llamadas)).toHaveLength(0);
  });

  it("el diálogo con la clave no se cierra con Escape, solo con el botón", async () => {
    api();
    montar(<Equipos />, "/configuracion/equipos");
    await userEvent.click(await screen.findByRole("button", { name: /Emitir clave/ }));
    await screen.findByText(CLAVE);
    await userEvent.keyboard("{Escape}");
    // Se espera más que la animación de salida antes de revisar que siga abierto.
    await new Promise((listo) => setTimeout(listo, 600));
    expect(screen.getByText(CLAVE)).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Ya la guardé" }));
    await waitFor(() => expect(screen.queryByText(CLAVE)).not.toBeInTheDocument());
  });

  it("si el navegador no deja copiar, avisa que se copie a mano", async () => {
    api();
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText: () => Promise.reject(new Error("sin HTTPS")) },
    });
    montar(<Equipos />, "/configuracion/equipos");
    await userEvent.click(await screen.findByRole("button", { name: /Emitir clave/ }));
    await userEvent.click(await screen.findByRole("button", { name: /Copiar/ }));
    expect(await screen.findByText(/No se pudo copiar/)).toBeInTheDocument();
  });

  it("revocar pide confirmación", async () => {
    const llamadas = api();
    montar(<Equipos />, "/configuracion/equipos");
    await userEvent.click(await screen.findByRole("button", { name: /Revocar/ }));
    const dialogo = await screen.findByRole("dialog");
    expect(posts(llamadas)).toHaveLength(0);
    await userEvent.click(within(dialogo).getByRole("button", { name: "Revocar credencial" }));
    await waitFor(() => expect(posts(llamadas).map((l) => l.ruta)).toEqual(["/equipos/1/revocar/"]));
  });
});
