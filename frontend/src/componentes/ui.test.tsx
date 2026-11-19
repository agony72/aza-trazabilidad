import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it } from "vitest";

import { Cajon, Dialogo } from "./ui";

const esperar = (ms: number) => new Promise((listo) => setTimeout(listo, ms));

/** Formulario como los de configuración: el padre pasa una función de cierre nueva en cada render. */
function Formulario({ comoCajon = false }: { comoCajon?: boolean }) {
  const [datos, setDatos] = useState({ usuario: "", clave: "" });
  const campos = (
    <>
      <input aria-label="Usuario" value={datos.usuario} onChange={(e) => setDatos({ ...datos, usuario: e.target.value })} />
      <input aria-label="Clave" value={datos.clave} onChange={(e) => setDatos({ ...datos, clave: e.target.value })} />
    </>
  );
  const cerrar = () => setDatos({ usuario: "", clave: "" });
  return comoCajon ? (
    <Cajon abierto titulo="Detalle" alCerrar={cerrar}>
      {campos}
    </Cajon>
  ) : (
    <Dialogo abierto titulo="Nuevo usuario" alCerrar={cerrar} acciones={null}>
      {campos}
    </Dialogo>
  );
}

describe.each([
  { nombre: "diálogo", comoCajon: false },
  { nombre: "panel lateral", comoCajon: true },
])("foco dentro de un $nombre", ({ comoCajon }) => {
  it("al abrirse, el foco queda en el primer campo", async () => {
    render(<Formulario comoCajon={comoCajon} />);
    await esperar(50);
    expect(screen.getByLabelText("Usuario")).toHaveFocus();
  });

  it("escribir en otro campo no devuelve el foco al primero", async () => {
    const persona = userEvent.setup();
    render(<Formulario comoCajon={comoCajon} />);
    await esperar(50);
    await persona.click(screen.getByLabelText("Clave"));
    await persona.keyboard("A");
    await esperar(50);
    await persona.keyboard("bc#1234");
    await esperar(50);
    expect(screen.getByLabelText("Clave")).toHaveValue("Abc#1234");
    expect(screen.getByLabelText("Usuario")).toHaveValue("");
    expect(screen.getByLabelText("Clave")).toHaveFocus();
  });
});
