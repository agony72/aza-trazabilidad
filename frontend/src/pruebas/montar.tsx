/** Monta una pantalla con la sesión, las notificaciones y una API simulada, para probarla como la usa una persona. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter, Route, Routes } from "react-router";

import type { Capacidad } from "../api/tipos";
import { ProveedorNotificaciones } from "../componentes/Notificaciones";
import { ProveedorSesion } from "../sesion/SesionContexto";

export interface Llamada {
  metodo: string;
  ruta: string;
  cuerpo: unknown;
}

type Respondedor = (ruta: string, metodo: string) => unknown;

function json(estado: number, cuerpo: unknown) {
  return Promise.resolve(new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } }));
}

/**
 * Reemplaza fetch por una API falsa. `responder` recibe la ruta sin /api/v1 ni parámetros y el método,
 * y devuelve el cuerpo de la respuesta (o una Response, para simular un error); las llamadas quedan guardadas para revisarlas en la prueba.
 */
export function simularApi(capacidades: Capacidad[], responder: Respondedor): Llamada[] {
  const llamadas: Llamada[] = [];
  vi.spyOn(globalThis, "fetch").mockImplementation((entrada, opciones) => {
    const url = new URL(String(entrada), "http://localhost");
    const ruta = url.pathname.replace(/^\/api\/v1/, "");
    const metodo = opciones?.method ?? "GET";
    llamadas.push({ metodo, ruta: ruta + url.search, cuerpo: opciones?.body ? JSON.parse(String(opciones.body)) : null });
    if (ruta === "/auth/csrf/") return json(200, { csrf: "token" });
    if (ruta === "/auth/sesion/") {
      return json(200, { id: 1, username: "prueba", nombre: "Persona de prueba", rol: { codigo: "ADMINISTRADOR", nombre: "Administrador" }, capacidades });
    }
    const cuerpo = responder(ruta, metodo);
    // Si la prueba entrega una Response armada (por ejemplo, un error), se usa tal cual.
    if (cuerpo instanceof Response) return Promise.resolve(cuerpo);
    return json(metodo === "POST" ? 201 : 200, cuerpo);
  });
  return llamadas;
}

/** `patron` es la ruta con parámetros (por ejemplo /expediente/:codigo); si se omite, se usa la ruta tal cual. */
export function montar(elemento: ReactElement, ruta: string, patron?: string) {
  const cliente = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const camino = patron ?? ruta.split("?")[0] ?? ruta;
  render(
    <QueryClientProvider client={cliente}>
      <ProveedorSesion>
        <ProveedorNotificaciones>
          <MemoryRouter initialEntries={[ruta]}>
            <Routes>
              <Route path={camino} element={elemento} />
            </Routes>
          </MemoryRouter>
        </ProveedorNotificaciones>
      </ProveedorSesion>
    </QueryClientProvider>,
  );
  return cliente;
}
