/** Punto de entrada del frontend: aplica el tema y monta la aplicación. */
import { MotionConfig } from "motion/react";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./app/App";
import { aplicarTemaInicial } from "./app/tema";
import "./estilos/base.css";
import "./estilos/componentes.css";
import "./estilos/paginas.css";

aplicarTemaInicial();

const raiz = document.getElementById("raiz");
if (!raiz) throw new Error("No se encontró el elemento raíz");

createRoot(raiz).render(
  <StrictMode>
    {/* Si el sistema operativo pide reducir el movimiento, las animaciones de desplazamiento se omiten. */}
    <MotionConfig reducedMotion="user">
      <App />
    </MotionConfig>
  </StrictMode>,
);
