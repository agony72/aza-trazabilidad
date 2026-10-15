import { useMotionValueEvent, useReducedMotion, useSpring } from "motion/react";
import { useEffect, useRef } from "react";

import type { Estado, PuntoTendencia } from "../api/tipos";
import { COLOR_ESTADO } from "../utilidades/estados";

const C = 120;
const R = 92;

/** 0° arriba y sentido horario: la misma convención del sistema de captura (APP-AZA). */
function polar(grados: number, radio: number): [number, number] {
  const rad = (grados * Math.PI) / 180;
  return [C + radio * Math.sin(rad), C - radio * Math.cos(rad)];
}

function sector(desde: number, hasta: number, radio: number): string {
  const [x1, y1] = polar(desde, radio);
  const [x2, y2] = polar(hasta, radio);
  const grande = hasta - desde > 180 ? 1 : 0;
  return `M ${C} ${C} L ${x1} ${y1} A ${radio} ${radio} 0 ${grande} 1 ${x2} ${y2} Z`;
}

/** Ángulo acumulado para que la aguja gire siempre por el camino más corto (350° → 10° avanza 20°). */
function useGiroCorto(angulo: number | null): number {
  const anterior = useRef<number | null>(null);
  // Sin medición, la aguja se oculta y conserva la última posición.
  if (angulo === null) return anterior.current ?? 0;
  if (anterior.current === null) {
    anterior.current = angulo;
    return angulo;
  }
  const actual = ((anterior.current % 360) + 360) % 360;
  let delta = angulo - actual;
  if (delta > 180) delta -= 360;
  if (delta < -180) delta += 360;
  anterior.current += delta;
  return anterior.current;
}

interface Props {
  angulo: number | null;
  estado: Estado;
  limiteMin: number | null;
  limiteMax: number | null;
  anteriores?: PuntoTendencia[];
  descripcion: string;
}

export function Dial({ angulo, estado, limiteMin, limiteMax, anteriores = [], descripcion }: Props) {
  const giro = useGiroCorto(angulo);
  const color = COLOR_ESTADO[estado];
  const aguja = useRef<SVGGElement>(null);
  const reducido = useReducedMotion();
  const resorte = useSpring(giro, { stiffness: 90, damping: 16 });
  useEffect(() => {
    if (reducido) resorte.jump(giro);
    else resorte.set(giro);
  }, [giro, resorte, reducido]);
  useMotionValueEvent(resorte, "change", (valor) => aguja.current?.setAttribute("transform", `rotate(${valor} ${C} ${C})`));

  return (
    <svg className="dial" viewBox="0 0 240 240" role="img" aria-label={descripcion}>
      <circle cx={C} cy={C} r={R} fill="var(--superficie-2)" stroke="var(--borde-fuerte)" strokeWidth="1" />

      {limiteMin !== null && limiteMax !== null && (
        <path d={sector(limiteMin, limiteMax, R)} fill="var(--banda)" stroke="var(--ok)" strokeOpacity="0.5" strokeWidth="1" />
      )}

      {/* Ejes de cuadrantes, como en la imagen diagnóstica de la planta */}
      <line x1={C} y1={C - R} x2={C} y2={C + R} stroke="var(--grilla)" strokeWidth="1" />
      <line x1={C - R} y1={C} x2={C + R} y2={C} stroke="var(--grilla)" strokeWidth="1" />

      {Array.from({ length: 12 }, (_, i) => i * 30).map((g) => {
        const [x1, y1] = polar(g, R);
        const [x2, y2] = polar(g, R - (g % 90 === 0 ? 8 : 5));
        return <line key={g} x1={x1} y1={y1} x2={x2} y2={y2} stroke="var(--texto-3)" strokeWidth="1" />;
      })}
      {[0, 90, 180, 270].map((g) => {
        const [x, y] = polar(g, R + 14);
        return (
          <text key={g} x={x} y={y} className="grafico__eje" textAnchor="middle" dominantBaseline="central">
            {g}°
          </text>
        );
      })}

      {anteriores.map((p) => {
        if (p.angulo_salida === null) return null;
        const [x, y] = polar(p.angulo_salida, R - 14);
        return <circle key={p.id} cx={x} cy={y} r={2.6} fill={COLOR_ESTADO[p.estado]} opacity={0.55} />;
      })}

      {/* La rotación se aplica como atributo SVG con el centro del plato explícito. */}
      <g ref={aguja} transform={`rotate(${giro} ${C} ${C})`} visibility={angulo === null ? "hidden" : "visible"}>
        <line x1={C} y1={C + 14} x2={C} y2={C - R + 4} stroke={color} strokeWidth="3" strokeLinecap="round" />
        <circle cx={C} cy={C - R + 4} r="5" fill={color} stroke="var(--superficie)" strokeWidth="2" />
      </g>
      <circle cx={C} cy={C} r="5" fill="var(--superficie)" stroke="var(--texto-3)" strokeWidth="1.5" />
    </svg>
  );
}
