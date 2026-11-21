import { useEffect, useState } from "react";

/** Devuelve el valor solo cuando deja de cambiar por `espera` ms; así una búsqueda no consulta en cada tecla. */
export function useValorDiferido<T>(valor: T, espera = 400): T {
  const [diferido, setDiferido] = useState(valor);
  useEffect(() => {
    const reloj = window.setTimeout(() => setDiferido(valor), espera);
    return () => window.clearTimeout(reloj);
  }, [valor, espera]);
  return diferido;
}
