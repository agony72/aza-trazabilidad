import { useEffect, useRef, useState } from "react";

/** Ancho disponible de un contenedor, para dibujar el SVG a su tamaño real sin deformar el texto. */
export function useAncho<T extends HTMLElement>(inicial = 640) {
  const referencia = useRef<T>(null);
  const [ancho, setAncho] = useState(inicial);

  useEffect(() => {
    const elemento = referencia.current;
    if (!elemento || typeof ResizeObserver === "undefined") return;
    const observador = new ResizeObserver(([entrada]) => {
      if (entrada) setAncho(Math.max(280, Math.round(entrada.contentRect.width)));
    });
    observador.observe(elemento);
    return () => observador.disconnect();
  }, []);

  return [referencia, ancho] as const;
}
