import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertOctagon, Layers, MessageSquarePlus, WifiOff } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import { Link } from "react-router";

import { api, ErrorApi } from "../api/cliente";
import { useCatalogos } from "../api/consultas";
import type { LoteEnCurso, ResultadosTurno as DatosTurno, Vigente } from "../api/tipos";
import { EstadoInspeccion } from "../componentes/EstadoInspeccion";
import { useNotificar } from "../componentes/Notificaciones";
import { Aviso, Campo, Cargando, Dialogo, Tarjeta, Vacio } from "../componentes/ui";
import { CifraAnimada } from "../graficos/CifraAnimada";
import { Dial } from "../graficos/Dial";
import { COLOR_ESTADO } from "../utilidades/estados";
import { LeyendaEstados, Tendencia } from "../graficos/Tendencia";
import { useSesion } from "../sesion/SesionContexto";
import {
  formatearAngulo,
  formatearFechaHora,
  formatearHora,
  formatearHoraMinuto,
  formatearNumero,
  hace,
} from "../utilidades/formato";
import { explicarResultado } from "../utilidades/resultado";
import { PanelInspeccion } from "./Historico";
import "./Planta.css";

const INTERVALO_MS = 5000; // La vista se actualiza sola en menos de diez segundos.

/** Resultado vigente y tendencia: lo que el operador necesita para decidir el batch siguiente. */
export function Planta() {
  const { puede } = useSesion();
  // Se guarda el batch al abrir el diálogo: la vista se refresca cada 5 s y, si se tomara
  // siempre el último, la observación podría quedar anotada en un batch que llegó después.
  const [observando, setObservando] = useState<{ id: number; gatillo: number } | null>(null);
  const [cambiandoLote, setCambiandoLote] = useState(false);
  const [seleccion, setSeleccion] = useState<number | null>(null);
  const gestionaLote = puede("gestionar_lote_en_curso");

  const consulta = useQuery({
    queryKey: ["vigente"],
    queryFn: ({ signal }) => api<Vigente>("/monitoreo/vigente/", { senal: signal }),
    refetchInterval: INTERVALO_MS,
    // La pantalla de planta queda abierta todo el turno, aunque la pestaña no tenga el foco.
    refetchIntervalInBackground: true,
    retry: 1,
  });

  if (consulta.isPending) return <Cargando filas={6} />;
  const datos = consulta.data;
  if (!datos) {
    const sinRed = consulta.error instanceof ErrorApi && consulta.error.estado === 0;
    return <Aviso tipo="error">{sinRed ? "Sin conexión con el servidor." : (consulta.error as Error).message}</Aviso>;
  }

  const ultimo = datos.ultimo;

  return (
    <div className="pagina planta">
      <dl className="planta__contexto">
        <div>
          <dt>Receta</dt>
          <dd>{datos.receta ?? "Sin receta activa"}</dd>
        </div>
        <div>
          <dt>Lote</dt>
          <dd>{datos.lote_en_curso?.codigo ?? "Sin lote en curso"}</dd>
        </div>
        <div>
          <dt>Tolerancia</dt>
          <dd>
            {datos.bandas
              ? `${formatearNumero(datos.bandas.limite_min, 0)}° a ${formatearNumero(datos.bandas.limite_max, 0)}°`
              : "Sin versión vigente"}
          </dd>
        </div>
        <div>
          <dt>Actualizado</dt>
          <dd>{formatearHora(new Date(consulta.dataUpdatedAt).toISOString())}</dd>
        </div>
        {gestionaLote && (
          <div className="planta__cambio-lote">
            <button type="button" className="boton boton--secundario boton--chico" onClick={() => setCambiandoLote(true)}>
              <Layers size={15} aria-hidden="true" />
              Cambiar lote
            </button>
          </div>
        )}
      </dl>

      {!datos.lote_en_curso && (
        <Aviso tipo="alerta">
          <strong>No hay un lote en curso.</strong> Mientras no se inicie uno, los resultados de la cámara no se pueden
          registrar.
        </Aviso>
      )}

      {consulta.isError && (
        <Aviso tipo="alerta">
          <strong>Sin conexión: el dato en pantalla puede no ser el más reciente.</strong> Se muestra el último recibido.
        </Aviso>
      )}

      <AnimatePresence initial={false}>
        {datos.alerta_rechazos && (
          <motion.div
            className="planta__alerta"
            role="alert"
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.2 }}
          >
            <AlertOctagon size={20} aria-hidden="true" />
            <div>
              <strong>{datos.rechazos_consecutivos} rechazos consecutivos.</strong> Revise el ajuste del batch siguiente.
              La alerta se mantiene hasta el próximo resultado aprobado.
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {!ultimo ? (
        <Tarjeta>
          <Vacio icono={WifiOff} titulo={datos.mensaje ?? "Aún no hay inspecciones registradas para esta receta"}>
            La pantalla se actualiza sola cuando llegue el primer resultado desde la planta.
          </Vacio>
        </Tarjeta>
      ) : (
        <motion.section
          key={ultimo.id}
          className="tarjeta planta__vigente"
          aria-label="Último resultado"
          initial={{ boxShadow: `0 0 0 2px ${COLOR_ESTADO[ultimo.estado]}` }}
          animate={{ boxShadow: "0 0 0 0px transparent" }}
          transition={{ duration: 1.4, ease: "easeOut" }}
        >
          <div className="planta__lectura">
            <p className="planta__etiqueta">
              Último batch <span>{hace(ultimo.fecha_hora)}</span>
            </p>
            <p className="planta__angulo" aria-live="polite">
              {ultimo.angulo_salida === null ? (
                "—"
              ) : (
                <>
                  <CifraAnimada valor={ultimo.angulo_salida} />
                  <span>°</span>
                </>
              )}
            </p>
            <EstadoInspeccion estado={ultimo.estado} grande />
            <p className="planta__explicacion">{explicarResultado(ultimo)}</p>
            <dl className="planta__datos">
              <div>
                <dt>Gatillo</dt>
                <dd>{ultimo.numero_gatillo}</dd>
              </div>
              <div>
                <dt>Hora</dt>
                <dd>{formatearHora(ultimo.fecha_hora)}</dd>
              </div>
            </dl>
            <div className="fila">
              {puede("registrar_observacion") && (
                <button
                  type="button"
                  className="boton boton--secundario"
                  onClick={() => setObservando({ id: ultimo.id, gatillo: ultimo.numero_gatillo })}
                >
                  <MessageSquarePlus size={16} aria-hidden="true" />
                  Registrar observación
                </button>
              )}
              <Link className="boton boton--fantasma" to={`/inspecciones/${ultimo.id}`}>
                Ver detalle
              </Link>
            </div>
          </div>
          <div className="planta__dial">
            <Dial
              angulo={ultimo.angulo_salida}
              estado={ultimo.estado}
              limiteMin={datos.bandas?.limite_min ?? null}
              limiteMax={datos.bandas?.limite_max ?? null}
              anteriores={datos.tendencia.slice(0, -1)}
              descripcion={
                ultimo.angulo_salida === null
                  ? "Sin medición del ángulo en el último batch"
                  : `Ángulo de salida ${formatearNumero(ultimo.angulo_salida, 1)} grados`
              }
            />
          </div>
        </motion.section>
      )}

      {datos.tendencia.length > 0 && (
        <Tarjeta
          titulo="Últimos batches"
          nota={
            datos.cantidad_tendencia < 20
              ? `${datos.cantidad_tendencia} de 20 disponibles para esta receta. Abra un punto para ver su detalle.`
              : "Los 20 más recientes de la receta activa. Abra un punto para ver su detalle."
          }
          acciones={<LeyendaEstados />}
        >
          <Tendencia
            puntos={datos.tendencia}
            limiteMin={datos.bandas?.limite_min ?? null}
            limiteMax={datos.bandas?.limite_max ?? null}
            alSeleccionar={setSeleccion}
          />
        </Tarjeta>
      )}

      <ResultadosDelTurno alSeleccionar={setSeleccion} />

      <PanelInspeccion id={seleccion} alCerrar={() => setSeleccion(null)} />
      <DialogoLote abierto={cambiandoLote} enCurso={datos.lote_en_curso} alCerrar={() => setCambiandoLote(false)} />

      {observando && (
        <DialogoObservacion
          abierto
          inspeccionId={observando.id}
          gatillo={observando.gatillo}
          alCerrar={() => setObservando(null)}
        />
      )}
    </div>
  );
}

function DialogoObservacion({
  abierto,
  inspeccionId,
  gatillo,
  alCerrar,
}: {
  abierto: boolean;
  inspeccionId: number;
  gatillo: number;
  alCerrar: () => void;
}) {
  const [texto, setTexto] = useState("");
  const notificar = useNotificar();
  const guardar = useMutation({
    mutationFn: () => api(`/inspecciones/${inspeccionId}/observaciones/`, { metodo: "POST", cuerpo: { texto: texto.trim() } }),
    onSuccess: () => {
      notificar("Observación registrada");
      setTexto("");
      alCerrar();
    },
  });
  const error = guardar.error instanceof ErrorApi ? (guardar.error.campo("texto") ?? guardar.error.message) : undefined;

  return (
    <Dialogo
      abierto={abierto}
      titulo={`Observación sobre el gatillo ${gatillo}`}
      descripcion="Queda anexada a la inspección con su nombre y la hora. El resultado medido no cambia."
      alCerrar={alCerrar}
      acciones={
        <>
          <button type="button" className="boton boton--fantasma" onClick={alCerrar}>
            Cancelar
          </button>
          <button
            type="button"
            className="boton boton--primario"
            disabled={guardar.isPending || texto.trim().length < 3}
            onClick={() => guardar.mutate()}
          >
            Registrar observación
          </button>
        </>
      }
    >
      <Campo etiqueta="Observación" error={error} ayuda={`${texto.length} de 500 caracteres`}>
        {(props) => (
          <textarea {...props} className="control" maxLength={500} value={texto} onChange={(e) => setTexto(e.target.value)} />
        )}
      </Campo>
    </Dialogo>
  );
}

const cuenta = (n: number, singular: string, plural: string) => `${n} ${n === 1 ? singular : plural}`;

/** Lo medido en el turno actual, para que el operador revise un batch anterior sin salir de la planta. */
function ResultadosDelTurno({ alSeleccionar }: { alSeleccionar: (id: number) => void }) {
  const consulta = useQuery({
    queryKey: ["turno"],
    queryFn: ({ signal }) => api<DatosTurno>("/monitoreo/turno/", { senal: signal }),
    refetchInterval: INTERVALO_MS * 3,
    retry: 1,
  });
  const d = consulta.data;
  if (!d) return null;
  const parcial = d.total > d.resultados.length ? ` Se muestran los últimos ${d.resultados.length}.` : "";
  return (
    <Tarjeta
      titulo={`Resultados del turno ${d.turno}`}
      nota={`Desde las ${formatearHoraMinuto(d.desde)}: ${cuenta(d.total, "batch", "batches")}, ${cuenta(d.aprobados, "aprobado", "aprobados")}, ${cuenta(d.rechazados, "rechazado", "rechazados")} y ${cuenta(d.no_concluyentes, "no concluyente", "no concluyentes")}.${parcial}`}
      sinMargen
    >
      {d.resultados.length === 0 ? (
        <Vacio titulo="Aún no hay resultados en este turno" />
      ) : (
        <div className="tabla-contenedor planta__turno">
          <table className="tabla">
            <thead>
              <tr>
                <th>Hora</th>
                <th className="num">Gatillo</th>
                <th>Lote</th>
                <th className="num">Ángulo</th>
                <th>Estado</th>
              </tr>
            </thead>
            <tbody>
              {d.resultados.map((fila) => (
                <tr
                  key={fila.id}
                  className="fila-accion"
                  tabIndex={0}
                  onClick={() => alSeleccionar(fila.id)}
                  onKeyDown={(e) => e.key === "Enter" && alSeleccionar(fila.id)}
                >
                  <td className="nowrap">{formatearHora(fila.fecha_hora)}</td>
                  <td className="num tenue">{fila.numero_gatillo}</td>
                  <td className="nowrap">{fila.lote}</td>
                  <td className="num">{formatearAngulo(fila.angulo_salida, 1)}</td>
                  <td>
                    <EstadoInspeccion estado={fila.estado} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Tarjeta>
  );
}

/**
 * Cambio de orden de producción. Iniciar un lote cierra el anterior en el mismo instante;
 * cerrar sin iniciar otro deja la línea sin lote, por eso pide confirmación.
 */
function DialogoLote({
  abierto,
  enCurso,
  alCerrar,
}: {
  abierto: boolean;
  enCurso: LoteEnCurso | null;
  alCerrar: () => void;
}) {
  const catalogos = useCatalogos();
  const notificar = useNotificar();
  const clienteConsultas = useQueryClient();
  const [datos, setDatos] = useState({ receta: "", codigo: "" });
  const [confirmandoCierre, setConfirmandoCierre] = useState(false);

  function terminar(mensaje: string) {
    notificar(mensaje);
    void clienteConsultas.invalidateQueries({ queryKey: ["vigente"] });
    void clienteConsultas.invalidateQueries({ queryKey: ["turno"] });
    cerrar();
  }
  const iniciar = useMutation({
    mutationFn: () =>
      api<{ codigo: string }>("/lotes/en-curso/", {
        metodo: "POST",
        cuerpo: { receta: Number(datos.receta), codigo: datos.codigo.trim() },
      }),
    onSuccess: (lote) => terminar(`Lote ${lote.codigo} iniciado`),
  });
  const cerrarLote = useMutation({
    mutationFn: () => api("/lotes/en-curso/cerrar/", { metodo: "POST" }),
    onSuccess: () => terminar("Lote cerrado"),
  });
  function cerrar() {
    setDatos({ receta: "", codigo: "" });
    setConfirmandoCierre(false);
    iniciar.reset();
    cerrarLote.reset();
    alCerrar();
  }
  const falla = iniciar.error ?? cerrarLote.error;
  const error = falla instanceof ErrorApi ? falla : null;

  return (
    <Dialogo
      abierto={abierto}
      titulo="Lote en curso"
      descripcion={
        enCurso
          ? `${enCurso.codigo}, ${enCurso.receta}, desde el ${formatearFechaHora(enCurso.fecha_inicio)}.`
          : "No hay un lote en curso."
      }
      alCerrar={cerrar}
      acciones={
        confirmandoCierre ? (
          <>
            <button type="button" className="boton boton--fantasma" onClick={() => setConfirmandoCierre(false)}>
              Volver
            </button>
            <button
              type="button"
              className="boton boton--peligro"
              disabled={cerrarLote.isPending}
              onClick={() => cerrarLote.mutate()}
            >
              Cerrar lote
            </button>
          </>
        ) : (
          <>
            <button type="button" className="boton boton--fantasma" onClick={cerrar}>
              Cancelar
            </button>
            {enCurso && (
              <button type="button" className="boton boton--secundario" onClick={() => setConfirmandoCierre(true)}>
                Cerrar sin iniciar otro
              </button>
            )}
            <button
              type="button"
              className="boton boton--primario"
              disabled={!datos.receta || iniciar.isPending}
              onClick={() => iniciar.mutate()}
            >
              Iniciar lote
            </button>
          </>
        )
      }
    >
      {confirmandoCierre && enCurso ? (
        <Aviso tipo="alerta">
          Se cerrará {enCurso.codigo} y la línea quedará sin lote en curso. Los resultados que lleguen no se podrán registrar
          hasta que se inicie otro.
        </Aviso>
      ) : (
        <>
          <Campo etiqueta="Receta del lote nuevo" error={error?.campo("receta")}>
            {(p) => (
              <select
                {...p}
                className="control"
                value={datos.receta}
                onChange={(e) => setDatos({ ...datos, receta: e.target.value })}
              >
                <option value="">Seleccione una receta</option>
                {catalogos.data?.recetas
                  .filter((r) => r.activa)
                  .map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.nombre}
                    </option>
                  ))}
              </select>
            )}
          </Campo>
          <Campo
            etiqueta="Código de la orden (opcional)"
            ayuda="Si lo deja vacío, se genera solo con el correlativo del mes."
            error={error?.campo("codigo")}
          >
            {(p) => (
              <input
                {...p}
                className="control"
                maxLength={40}
                value={datos.codigo}
                onChange={(e) => setDatos({ ...datos, codigo: e.target.value })}
              />
            )}
          </Campo>
          {enCurso && (
            <p className="texto-tenue">Al iniciar el lote nuevo, {enCurso.codigo} se cierra en ese mismo momento.</p>
          )}
        </>
      )}
      {error && !Object.keys(error.errores).length && <Aviso tipo="error">{error.message}</Aviso>}
    </Dialogo>
  );
}
