import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, BellOff, Check } from "lucide-react";
import { motion } from "motion/react";
import { useState } from "react";
import { Link } from "react-router";

import { api } from "../api/cliente";
import type { Evento, Indicadores, Pagina, Vigente } from "../api/tipos";
import { EstadoInspeccion } from "../componentes/EstadoInspeccion";
import { useNotificar } from "../componentes/Notificaciones";
import { Aviso, CabeceraPagina, Esqueleto, MensajeError, Segmentado, Tarjeta, Vacio } from "../componentes/ui";
import { CifraAnimada } from "../graficos/CifraAnimada";
import { LineaDiaria } from "../graficos/LineaDiaria";
import { useSesion } from "../sesion/SesionContexto";
import { formatearAngulo, formatearPorcentaje, hace, hoyIso } from "../utilidades/formato";
import { explicarResultado } from "../utilidades/resultado";

type Periodo = "hoy" | "7" | "30";
const DIAS: Record<Periodo, number> = { hoy: 0, "7": 6, "30": 29 };

/** Panel de inicio del supervisor: cómo va el proceso y qué requiere atención. */
export function Resumen() {
  const [periodo, setPeriodo] = useState<Periodo>("7");
  const desde = hoyIso(-DIAS[periodo]);

  const indicadores = useQuery({
    queryKey: ["indicadores", periodo],
    queryFn: () => api<Indicadores>("/indicadores/", { parametros: { desde, hasta: hoyIso() }, automatica: true }),
    // Mientras llegan los datos del nuevo período se siguen viendo los anteriores, así el panel no parpadea.
    placeholderData: keepPreviousData,
    refetchInterval: 30_000,
  });
  const d = indicadores.data;

  return (
    <div className="pagina">
      <CabeceraPagina
        titulo="Resumen"
        descripcion="Las inspecciones sin receta o no concluyentes no cuentan en la tasa de aprobación."
        acciones={
          <Segmentado
            etiqueta="Período"
            valor={periodo}
            alCambiar={setPeriodo}
            opciones={[
              { valor: "hoy", texto: "Hoy" },
              { valor: "7", texto: "7 días" },
              { valor: "30", texto: "30 días" },
            ]}
          />
        }
      />
      <MensajeError error={indicadores.error} />
      {d?.mensaje && <Aviso tipo="alerta">{d.mensaje}</Aviso>}

      <div className="cifras">
        <Cifra
          etiqueta="Tasa de aprobación"
          valor={d?.tasa_aprobacion}
          formato={(v) => <><CifraAnimada valor={v} /> %</>}
          nota={d ? `${d.aprobadas.toLocaleString("es-CL")} de ${d.computables.toLocaleString("es-CL")} evaluadas` : ""}
        />
        <Cifra
          etiqueta="Rechazos"
          valor={d?.rechazadas}
          formato={(v) => <CifraAnimada valor={v} decimales={0} />}
          nota={d && d.computables ? `${formatearPorcentaje((100 * d.rechazadas) / d.computables)} de lo evaluado` : ""}
        />
        <Cifra
          etiqueta="Desviación media"
          valor={d?.desviacion_media}
          formato={(v) => <><CifraAnimada valor={v} decimales={2} />°</>}
          nota="Distancia al centro de la tolerancia"
        />
        <Cifra
          etiqueta="Inspecciones"
          valor={d?.registros}
          formato={(v) => <CifraAnimada valor={v} decimales={0} />}
          nota={d ? `${d.excluidas.no_concluyentes + d.excluidas.sin_receta} sin evaluar` : ""}
        />
      </div>

      <div className="rejilla-principal">
        <Tarjeta titulo="Tasa de aprobación diaria" nota={`Días con menos de ${d?.minimo_registros ?? 5} registros quedan sin valor`}>
          {d ? (
            <LineaDiaria
              titulo="Tasa de aprobación diaria"
              unidad=" %"
              dominio={[0, 100]}
              puntos={d.serie_diaria.map((s) => ({
                dia: s.dia,
                valor: s.tasa_aprobacion,
                detalle: `${s.computables} evaluadas de ${s.total}`,
              }))}
            />
          ) : (
            <Esqueleto alto={200} />
          )}
        </Tarjeta>
        <EnVivo />
      </div>

      <div className="rejilla-2">
        <Tarjeta titulo="Por receta">
          {!d ? (
            <Esqueleto alto={120} />
          ) : d.por_receta.length === 0 ? (
            <Vacio titulo="Sin inspecciones en el período" />
          ) : (
            <div className="barras">
              {d.por_receta.map((r) => (
                <div className="barra" key={r.receta_id}>
                  <span className="barra__nombre">
                    {r.receta}
                    <small>
                      {r.computables} evaluadas, desviación {formatearAngulo(r.desviacion_media)}
                    </small>
                  </span>
                  <span className="barra__pista" aria-hidden="true">
                    <motion.span
                      className="barra__relleno"
                      initial={{ width: 0 }}
                      animate={{ width: `${r.tasa_aprobacion ?? 0}%` }}
                      transition={{ duration: 0.6, ease: [0.2, 0.8, 0.2, 1] }}
                    />
                  </span>
                  <span className="barra__valor">{formatearPorcentaje(r.tasa_aprobacion)}</span>
                </div>
              ))}
            </div>
          )}
        </Tarjeta>
        <AlarmasPendientes />
      </div>
    </div>
  );
}

function Cifra({
  etiqueta,
  valor,
  formato,
  nota,
}: {
  etiqueta: string;
  valor: number | null | undefined;
  formato: (v: number) => React.ReactNode;
  nota: string;
}) {
  return (
    <div className="tarjeta cifra">
      <span className="cifra__etiqueta">{etiqueta}</span>
      <span className="cifra__valor">{valor === undefined ? <Esqueleto alto={30} ancho={90} /> : valor === null ? "—" : formato(valor)}</span>
      <span className="cifra__nota">{nota || " "}</span>
    </div>
  );
}

function EnVivo() {
  const vigente = useQuery({
    queryKey: ["vigente", "resumen"],
    queryFn: () => api<Vigente>("/monitoreo/vigente/", { automatica: true }),
    refetchInterval: 5000,
  });
  const v = vigente.data;
  const u = v?.ultimo;
  return (
    <Tarjeta
      titulo="En planta ahora"
      nota={v?.receta ? `${v.receta}, lote ${v.lote}` : undefined}
      acciones={
        <Link to="/planta" className="boton boton--fantasma boton--chico">
          Ver planta
          <ArrowRight size={14} aria-hidden="true" />
        </Link>
      }
    >
      {!v ? (
        <Esqueleto alto={120} />
      ) : !u ? (
        <Vacio titulo="Aún no hay resultados" />
      ) : (
        <div className="pila">
          <div className="fila" style={{ justifyContent: "space-between" }}>
            <span className="cifra__valor">
              {u.angulo_salida === null ? "Sin medición" : <><CifraAnimada valor={u.angulo_salida} />°</>}
            </span>
            <EstadoInspeccion estado={u.estado} />
          </div>
          <p className="texto-2" style={{ fontSize: "var(--t-13)" }}>
            {explicarResultado(u)}
          </p>
          <p className="texto-tenue" style={{ fontSize: "var(--t-12)" }}>
            Gatillo {u.numero_gatillo}, {hace(u.fecha_hora)}
            {v.alerta_rechazos && <strong style={{ color: "var(--mal)" }}>. {v.rechazos_consecutivos} rechazos seguidos</strong>}
          </p>
        </div>
      )}
    </Tarjeta>
  );
}

function AlarmasPendientes() {
  const { puede } = useSesion();
  const notificar = useNotificar();
  const clienteConsultas = useQueryClient();
  const eventos = useQuery({
    queryKey: ["eventos-pendientes"],
    queryFn: () =>
      api<Pagina<Evento>>("/alarmas/eventos/", { parametros: { atendido: "false", tamano: 6 }, automatica: true }),
    // Las alarmas se revisan cada 15 segundos; con automatica el refresco no mantiene viva la sesión.
    refetchInterval: 15_000,
  });
  const atender = useMutation({
    mutationFn: (id: number) => api(`/alarmas/eventos/${id}/atender/`, { metodo: "POST" }),
    onSuccess: () => {
      notificar("Alarma marcada como atendida");
      // Se vuelve a pedir la lista para que la alarma atendida desaparezca de inmediato.
      void clienteConsultas.invalidateQueries({ queryKey: ["eventos-pendientes"] });
    },
  });
  const lista = eventos.data?.resultados ?? [];
  return (
    <Tarjeta titulo="Alarmas pendientes" nota={eventos.data?.total ? `${eventos.data.total} sin atender` : undefined} sinMargen>
      {eventos.isPending ? (
        <div style={{ padding: 20 }}>
          <Esqueleto alto={80} />
        </div>
      ) : lista.length === 0 ? (
        <Vacio icono={BellOff} titulo="Sin alarmas pendientes" />
      ) : (
        <ul className="lista-simple">
          {lista.map((e) => (
            <motion.li key={e.id} layout initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
              <span className={`punto punto--${e.severidad === "ALTA" || e.severidad === "CRITICA" ? "mal" : "aviso"}`} />
              <div>
                {e.mensaje}
                <span>
                  {e.lote ? `Lote ${e.lote}, ` : ""}
                  {hace(e.fecha_hora)}
                </span>
              </div>
              {puede("consultar_eventos") && (
                <button
                  type="button"
                  className="boton boton--fantasma boton--chico"
                  onClick={() => atender.mutate(e.id)}
                  disabled={atender.isPending}
                >
                  <Check size={14} aria-hidden="true" />
                  Atendida
                </button>
              )}
            </motion.li>
          ))}
        </ul>
      )}
    </Tarjeta>
  );
}

