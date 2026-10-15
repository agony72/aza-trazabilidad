import { useState } from "react";

import { formatearDiaMes, formatearNumero } from "../utilidades/formato";
import { useAncho } from "./useAncho";

export interface PuntoDiario {
  dia: string;
  valor: number | null;
  detalle: string;
}

interface Props {
  puntos: PuntoDiario[];
  unidad: string;
  dominio?: [number, number];
  titulo: string;
  alto?: number;
}

const M = { arriba: 16, derecha: 16, abajo: 28, izquierda: 48 };

/** Serie diaria de una sola medida: sin leyenda (el título la nombra), con cruz de lectura y tooltip. */
export function LineaDiaria({ puntos, unidad, dominio, titulo, alto = 220 }: Props) {
  const [contenedor, ancho] = useAncho<HTMLDivElement>();
  const [activo, setActivo] = useState<number | null>(null);

  const valores = puntos.map((p) => p.valor).filter((v): v is number => v !== null);
  const [d0, d1] = dominio ?? [Math.floor(Math.min(...valores, 0)), Math.ceil(Math.max(...valores, 1))];
  const anchoUtil = ancho - M.izquierda - M.derecha;
  const altoUtil = alto - M.arriba - M.abajo;
  const paso = puntos.length > 1 ? anchoUtil / (puntos.length - 1) : 0;
  const x = (i: number) => M.izquierda + (puntos.length > 1 ? i * paso : anchoUtil / 2);
  const y = (v: number) => M.arriba + altoUtil - ((v - d0) / (d1 - d0 || 1)) * altoUtil;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => d0 + (d1 - d0) * f);

  // Los días con datos insuficientes cortan la línea en vez de inventar un valor.
  let trazo = "";
  puntos.forEach((p, i) => {
    if (p.valor === null) return;
    const anterior = puntos[i - 1];
    trazo += `${i === 0 || !anterior || anterior.valor === null ? "M" : "L"} ${x(i)} ${y(p.valor)} `;
  });
  // Área bajo la línea solo cuando la serie no tiene huecos: no se rellena lo que no se midió.
  const completos = puntos.every((p) => p.valor !== null) && puntos.length > 1;
  const area = completos ? `${trazo} L ${x(puntos.length - 1)} ${y(d0)} L ${x(0)} ${y(d0)} Z` : null;
  const cadaCuanto = Math.max(1, Math.ceil(puntos.length / Math.max(2, Math.floor(anchoUtil / 70))));
  const punto = activo !== null ? puntos[activo] : undefined;

  return (
    <div className="grafico" ref={contenedor}>
      <svg width={ancho} height={alto} role="img" aria-label={titulo} onMouseLeave={() => setActivo(null)}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={M.izquierda} x2={ancho - M.derecha} y1={y(t)} y2={y(t)} stroke="var(--grilla)" />
            <text x={M.izquierda - 8} y={y(t)} className="grafico__eje" textAnchor="end" dominantBaseline="central">
              {formatearNumero(t, 0)}
              {unidad}
            </text>
          </g>
        ))}
        {puntos.map((p, i) =>
          i % cadaCuanto === 0 ? (
            <text key={p.dia} x={x(i)} y={alto - 8} className="grafico__eje" textAnchor="middle">
              {formatearDiaMes(p.dia)}
            </text>
          ) : null,
        )}
        {area && <path d={area} fill="var(--acento-suave)" />}
        <path d={trazo} fill="none" stroke="var(--acento)" strokeWidth="2" strokeLinejoin="round" />
        {puntos.length <= 10 &&
          puntos.map((p, i) =>
            p.valor === null ? null : (
              <circle key={`m-${p.dia}`} cx={x(i)} cy={y(p.valor)} r={3.5} fill="var(--acento)" stroke="var(--superficie)" strokeWidth={2} />
            ),
          )}
        {punto && activo !== null && punto.valor !== null && (
          <>
            <line x1={x(activo)} x2={x(activo)} y1={M.arriba} y2={alto - M.abajo} stroke="var(--borde-fuerte)" />
            <circle cx={x(activo)} cy={y(punto.valor)} r={5} fill="var(--acento)" stroke="var(--superficie)" strokeWidth={2} />
          </>
        )}
        {puntos.map((p, i) => (
          <rect
            key={p.dia}
            x={x(i) - Math.max(paso / 2, 8)}
            y={M.arriba}
            width={Math.max(paso, 16)}
            height={altoUtil}
            fill="transparent"
            onMouseEnter={() => setActivo(i)}
          />
        ))}
      </svg>
      {punto && activo !== null && (
        <div className="tooltip-grafico" style={{ left: x(activo), top: punto.valor === null ? M.arriba + 20 : y(punto.valor) }}>
          <strong>
            {punto.valor === null ? "Datos insuficientes" : `${formatearNumero(punto.valor, 1)}${unidad}`}
          </strong>
          {formatearDiaMes(punto.dia)}. {punto.detalle}
        </div>
      )}
    </div>
  );
}
