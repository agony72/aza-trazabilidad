import { useCallback, useEffect, useState } from "react";

export type Tema = "oscuro" | "claro";
const CLAVE = "aza-tema";

/** Preferencia visual de quien usa el equipo. No es un dato de sesión ni sensible. */
function leer(): Tema {
  try {
    return localStorage.getItem(CLAVE) === "claro" ? "claro" : "oscuro";
  } catch {
    return "oscuro";
  }
}

export function aplicarTemaInicial() {
  document.documentElement.dataset.tema = leer();
}

export function useTema() {
  const [tema, setTema] = useState<Tema>(leer);

  useEffect(() => {
    document.documentElement.dataset.tema = tema;
    try {
      // eslint-disable-next-line no-restricted-properties -- preferencia visual, no dato de sesión
      localStorage.setItem(CLAVE, tema);
    } catch {
      /* navegador sin almacenamiento: el tema vuelve al predeterminado */
    }
  }, [tema]);

  const alternar = useCallback(() => setTema((t) => (t === "oscuro" ? "claro" : "oscuro")), []);
  return { tema, alternar };
}
