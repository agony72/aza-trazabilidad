import { motion } from "motion/react";
import { useState } from "react";

import type { Estado, PuntoTendencia } from "../api/tipos";
import { textoEstado } from "../utilidades/estados";
import { formatearAngulo, formatearHora } from "../utilidades/formato";
import { COLOR_ESTADO } from "../utilidades/estados";
import { useAncho } from "./useAncho";

interface Props {
  puntos: PuntoTendencia[];
  limiteMin: number | null;
  limiteMax: number | null;
  alto?: number;
  /** Si se indica, cada punto se puede abrir para ver el detalle de esa inspección. */
  alSeleccionar?: (id: number) => void;
}

const M = { arriba: 12, derecha: 48, abajo: 12, izquierda: 40 };

/** Forma distinta por estado: la identidad nunca depende solo del color. */
function Marca({ x, y, estado, r = 4.5 }: { x: number; y: number; estado: Estado; r?: number }) {
  const color = COLOR_ESTADO[estado];
  switch (estado) {
    case "RECHAZADO":
      return (
        <rect
          x={x - r}
          y={y - r}
          width={r * 2}
          height={r * 2}
          transform={`rotate(45 ${x} ${y})`}
          fill={color}
          stroke="var(--superficie)"
          strokeWidth={2}
        />
      );
    case "NO_CONCLUYENTE":
      return <circle cx={x} cy={y} r={r} fill="var(--superficie)" stroke={color} strokeWidth={2} />;
    case "SIN_RECETA":
      return <rect x={x - r} y={y - r} width={r * 2} height={r * 2} fill={color} stroke="var(--superficie)" strokeWidth={2} />;
    default:
      return <circle cx={x} cy={y} r={r} fill={color} stroke="var(--superficie)" strokeWidth={2} />;
  }
}

export function Tendencia({ puntos, limiteMin, limiteMax, alto = 200, alSeleccionar }: Props) {
  const [contenedor, ancho] = useAncho<HTMLDivElement>();
  const [activo, setActivo] = useState<number | null>(null);

  // El plato es circular: 355° está a 10° del mínimo de 5°, no al otro extremo del gráfico.
  // Se grafica el ángulo equivalente más cercano a la tolerancia y el eje rotula el ángulo real.
  const centro = limiteMin !== null && limiteMax !== null ? (limiteMin + limiteMax) / 2 : 180;
  const valor = (a: number) => (a - centro > 180 ? a - 360 : centro - a > 180 ? a + 360 : a);
  const rotulo = (v: number) => `${Math.round(((v % 360) + 360) % 360)}°`;
  const valores = puntos.flatMap((p) => (p.angulo_salida === null ? [] : [valor(p.angulo_salida)]));
  if (limiteMin !== null) valores.push(limiteMin);
  if (limiteMax !== null) valores.push(limiteMax);
  if (valores.length === 0) valores.push(centro);
  const minimo = Math.min(...valores);
  const maximo = Math.max(...valores);
  const holgura = Math.max(5, (maximo - minimo) * 0.12);
  // Marcas del eje en ángulos redondos (múltiplos de 5, 10, 15, 30, 45 o 90), entre tres y cinco.
  const pasoEje = [5, 10, 15, 30, 45, 90].find((p) => (maximo - minimo + 2 * holgura) / p <= 4) ?? 90;
  const d0 = Math.floor((minimo - holgura) / pasoEje) * pasoEje;
  const d1 = Math.ceil((maximo + holgura) / pasoEje) * pasoEje;

  const anchoUtil = ancho - M.izquierda - M.derecha;
  const altoUtil = alto - M.arriba - M.abajo;
  const paso = puntos.length > 1 ? anchoUtil / (puntos.length - 1) : 0;
  const x = (i: number) => M.izquierda + (puntos.length > 1 ? i * paso : anchoUtil / 2);
  const y = (v: number) => M.arriba + altoUtil - ((v - d0) / (d1 - d0 || 1)) * altoUtil;
  const ticks = Array.from({ length: Math.round((d1 - d0) / pasoEje) + 1 }, (_, i) => d0 + i * pasoEje);
  // Un batch sin medición se marca sobre el eje inferior y corta la línea: no se inventa un ángulo.
  const yDe = (p: PuntoTendencia) => (p.angulo_salida === null ? alto - M.abajo : y(valor(p.angulo_salida)));
  const linea = puntos
    .map((p, i) => {
      if (p.angulo_salida === null) return "";
      const continua = i > 0 && puntos[i - 1]?.angulo_salida != null;
      return `${continua ? "L" : "M"} ${x(i)} ${yDe(p)}`;
    })
    .join(" ");
  const textoAngulo = (p: PuntoTendencia, decimales = 2) =>
    p.angulo_salida === null ? "sin medición" : formatearAngulo(p.angulo_salida, decimales);
  const punto = activo !== null ? puntos[activo] : undefined;
  const ultimo = puntos.length - 1;

  return (
    <div className="grafico" ref={contenedor}>
      <svg
        width={ancho}
        height={alto}
        role="img"
        aria-label={`Ángulo de salida de los últimos ${puntos.length} batches`}
        onMouseLeave={() => setActivo(null)}
      >
        {ticks.map((t) => (
          <g key={t}>
            <line x1={M.izquierda} x2={ancho - M.derecha} y1={y(t)} y2={y(t)} stroke="var(--grilla)" />
            <text x={M.izquierda - 8} y={y(t)} className="grafico__eje" textAnchor="end" dominantBaseline="central">
              {rotulo(t)}
            </text>
          </g>
        ))}

        {limiteMin !== null && limiteMax !== null && (
          <g>
            <rect x={M.izquierda} width={anchoUtil} y={y(limiteMax)} height={y(limiteMin) - y(limiteMax)} fill="var(--banda)" />
            {[limiteMax, limiteMin].map((l) => (
              <g key={l}>
                <line
                  x1={M.izquierda}
                  x2={ancho - M.derecha}
                  y1={y(l)}
                  y2={y(l)}
                  stroke="var(--ok)"
                  strokeOpacity="0.45"
                  strokeDasharray="3 4"
                />
                <text x={ancho - M.derecha + 6} y={y(l)} className="grafico__eje" dominantBaseline="central">
                  {l}°
                </text>
              </g>
            ))}
          </g>
        )}

        <path d={linea} fill="none" stroke="var(--texto-3)" strokeWidth="1.5" strokeLinejoin="round" />

        {punto && activo !== null && (
          <line x1={x(activo)} x2={x(activo)} y1={M.arriba} y2={alto - M.abajo} stroke="var(--borde-fuerte)" />
        )}

        {puntos.map((p, i) => (
          <g key={p.id}>
            {i === ultimo && (
              <motion.circle
                key={`pulso-${p.id}`}
                cx={x(i)}
                cy={yDe(p)}
                fill="none"
                stroke={COLOR_ESTADO[p.estado]}
                initial={{ r: 5, opacity: 0.7 }}
                animate={{ r: 16, opacity: 0 }}
                transition={{ duration: 1.2, ease: "easeOut" }}
              />
            )}
            <Marca x={x(i)} y={yDe(p)} estado={p.estado} r={i === activo ? 6 : 4.5} />
            <rect
              x={x(i) - Math.max(paso / 2, 10)}
              y={M.arriba}
              width={Math.max(paso, 20)}
              height={altoUtil}
              fill="transparent"
              tabIndex={0}
              role={alSeleccionar ? "button" : undefined}
              style={alSeleccionar ? { cursor: "pointer" } : undefined}
              onMouseEnter={() => setActivo(i)}
              onFocus={() => setActivo(i)}
              onBlur={() => setActivo(null)}
              onClick={() => alSeleccionar?.(p.id)}
              onKeyDown={(e) => e.key === "Enter" && alSeleccionar?.(p.id)}
              aria-label={`Gatillo ${p.numero_gatillo}, ${textoAngulo(p)}, ${textoEstado(p.estado)}`}
            />
          </g>
        ))}
      </svg>

      {punto && activo !== null && (
        <div className="tooltip-grafico" style={{ left: x(activo), top: yDe(punto) }}>
          <strong>{punto.angulo_salida === null ? "Sin medición" : formatearAngulo(punto.angulo_salida, 1)}</strong>
          {textoEstado(punto.estado)}, gatillo {punto.numero_gatillo}, {formatearHora(punto.fecha_hora)}
        </div>
      )}

      <div className="solo-lectores">
        <table>
          <caption>Últimos batches de la receta activa</caption>
          <thead>
            <tr>
              <th>Gatillo</th>
              <th>Hora</th>
              <th>Ángulo</th>
              <th>Estado</th>
            </tr>
          </thead>
          <tbody>
            {puntos.map((p) => (
              <tr key={p.id}>
                <td>{p.numero_gatillo}</td>
                <td>{formatearHora(p.fecha_hora)}</td>
                <td>{textoAngulo(p)}</td>
                <td>{textoEstado(p.estado)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function LeyendaEstados() {
  const estados: Estado[] = ["APROBADO", "RECHAZADO", "NO_CONCLUYENTE"];
  return (
    <ul className="leyenda" aria-label="Simbología">
      {estados.map((estado) => (
        <li key={estado}>
          <svg width="12" height="12" aria-hidden="true">
            <Marca x={6} y={6} estado={estado} r={4} />
          </svg>
          {textoEstado(estado)}
        </li>
      ))}
      <li>
        <svg width="16" height="10" aria-hidden="true">
          <rect width="16" height="10" fill="var(--banda)" />
        </svg>
        Tolerancia
      </li>
    </ul>
  );
}
