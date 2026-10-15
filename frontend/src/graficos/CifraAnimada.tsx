import { animate, useReducedMotion } from "motion/react";
import { useEffect, useRef, useState } from "react";

import { formatearNumero } from "../utilidades/formato";

/** Cifra que transita del valor anterior al nuevo: el cambio se percibe sin buscarlo. */
export function CifraAnimada({ valor, decimales = 1 }: { valor: number; decimales?: number }) {
  const reducido = useReducedMotion();
  const [mostrado, setMostrado] = useState(valor);
  const previo = useRef(valor);

  useEffect(() => {
    if (reducido) {
      setMostrado(valor);
      previo.current = valor;
      return;
    }
    const control = animate(previo.current, valor, {
      duration: 0.5,
      ease: [0.2, 0.8, 0.2, 1],
      onUpdate: setMostrado,
    });
    previo.current = valor;
    return () => control.stop();
  }, [valor, reducido]);

  return <>{formatearNumero(mostrado, decimales)}</>;
}
