import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";

import { EstadoInspeccion } from "../componentes/EstadoInspeccion";
import { ProveedorSesion } from "../sesion/SesionContexto";
import { Ingresar } from "./Ingresar";

function respuesta(estado: number, cuerpo: unknown) {
  return Promise.resolve(new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } }));
}

function montar() {
  const cliente = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={cliente}>
      <ProveedorSesion>
        <MemoryRouter initialEntries={["/ingresar"]}>
          <Routes>
            <Route path="/ingresar" element={<Ingresar />} />
            <Route path="/planta" element={<p>Pantalla de planta</p>} />
          </Routes>
        </MemoryRouter>
      </ProveedorSesion>
    </QueryClientProvider>,
  );
}

describe("inicio de sesión", () => {
  afterEach(() => vi.restoreAllMocks());

  it("muestra el mensaje literal cuando las credenciales son incorrectas", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((entrada) => {
      const url = String(entrada);
      if (url.endsWith("/auth/sesion/")) return respuesta(401, { detalle: "Debe iniciar sesión." });
      if (url.endsWith("/auth/csrf/")) return respuesta(200, { csrf: "token" });
      return respuesta(400, { detalle: "Usuario o clave incorrectos", codigo: "credenciales" });
    });
    montar();
    await userEvent.type(await screen.findByLabelText("Nombre de usuario"), "operador.aza");
    await userEvent.type(screen.getByLabelText("Clave"), "incorrecta");
    await userEvent.click(screen.getByRole("button", { name: /Ingresar/ }));
    expect(await screen.findByText("Usuario o clave incorrectos")).toBeInTheDocument();
    expect(screen.getByLabelText("Clave")).toHaveValue("");
  });

  it("lleva al operador a la pantalla de planta, sin usar una URL de destino externa", async () => {
    const llamadas: RequestInit[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation((entrada, opciones) => {
      const url = String(entrada);
      if (opciones) llamadas.push(opciones);
      if (url.endsWith("/auth/sesion/")) return respuesta(401, {});
      if (url.endsWith("/auth/csrf/")) return respuesta(200, { csrf: "token-csrf" });
      return respuesta(200, {
        id: 1, username: "operador.aza", nombre: "Operador", csrf: "nuevo",
        rol: { codigo: "OPERADOR", nombre: "Operador" }, capacidades: ["resultado_vigente"],
      });
    });
    montar();
    await userEvent.type(await screen.findByLabelText("Nombre de usuario"), "Operador.AZA");
    await userEvent.type(screen.getByLabelText("Clave"), "Clave-Segura#2026");
    await userEvent.click(screen.getByRole("button", { name: /Ingresar/ }));
    expect(await screen.findByText("Pantalla de planta")).toBeInTheDocument();
    const login = llamadas.find((o) => o.method === "POST");
    expect((login?.headers as Record<string, string>)["X-CSRFToken"]).toBe("token-csrf");
    expect(JSON.parse(String(login?.body)).username).toBe("operador.aza");
  });

  it("no envía el formulario vacío", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(() => respuesta(401, {}));
    montar();
    await userEvent.click(await screen.findByRole("button", { name: /Ingresar/ }));
    expect(await screen.findByText("Ingrese su nombre de usuario y su clave.")).toBeInTheDocument();
  });
});

describe("estado de una inspección", () => {
  it("comunica el estado con texto además del color", () => {
    render(<EstadoInspeccion estado="RECHAZADO" />);
    expect(screen.getByText("Rechazado")).toHaveClass("estado--RECHAZADO");
  });
});
