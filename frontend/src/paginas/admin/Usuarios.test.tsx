import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import type { Usuario } from "../../api/tipos";
import { montar, simularApi } from "../../pruebas/montar";
import { Usuarios } from "./Usuarios";

function usuario(id: number, username: string, nombre: string): Usuario {
  return {
    id, username, nombre, rol: { codigo: "OPERADOR", nombre: "Operador" }, activo: true,
    ultimo_acceso: null, fecha_alta: "2026-10-12T10:00:00-03:00",
  };
}

function api() {
  return simularApi(["administrar_usuarios"], (ruta) => {
    if (ruta === "/usuarios/") {
      // El id 1 es la persona conectada: a sí misma no se puede desactivar.
      const lista = [usuario(1, "prueba", "Persona de prueba"), usuario(2, "operador.aza", "Luis Fuentes")];
      return { total: 2, pagina: 1, paginas: 1, tamano: 20, resultados: lista };
    }
    if (ruta === "/roles/") return [{ codigo: "OPERADOR", nombre: "Operador" }];
    return usuario(2, "operador.aza", "Luis Fuentes");
  });
}

describe("desactivar un usuario", () => {
  afterEach(() => vi.restoreAllMocks());

  it("pide confirmación y no llama a la API hasta confirmar", async () => {
    const llamadas = api();
    montar(<Usuarios />, "/configuracion/usuarios");
    await userEvent.click(await screen.findByRole("button", { name: /Desactivar/ }));
    const dialogo = await screen.findByRole("dialog");
    expect(within(dialogo).getByText("Desactivar a Luis Fuentes")).toBeInTheDocument();
    expect(llamadas.some((l) => l.metodo === "POST")).toBe(false);

    await userEvent.click(within(dialogo).getByRole("button", { name: "Desactivar usuario" }));
    await waitFor(() =>
      expect(llamadas.find((l) => l.metodo === "POST")?.ruta).toBe("/usuarios/2/desactivar/"),
    );
  });

  it("al cancelar no cambia nada", async () => {
    const llamadas = api();
    montar(<Usuarios />, "/configuracion/usuarios");
    await userEvent.click(await screen.findByRole("button", { name: /Desactivar/ }));
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Cancelar" }));
    expect(llamadas.some((l) => l.metodo === "POST")).toBe(false);
  });
});
