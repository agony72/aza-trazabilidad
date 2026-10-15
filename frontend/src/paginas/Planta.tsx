import { useMutation, useQuery } from "@tanstack/react-query";
import { AlertOctagon, MessageSquarePlus, WifiOff } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import { Link } from "react-router";

import { api, ErrorApi } from "../api/cliente";
import type { Vigente } from "../api/tipos";
import { EstadoInspeccion } from "../componentes/EstadoInspeccion";
import { useNotificar } from "../componentes/Notificaciones";
import { Aviso, Campo, Cargando, Dialogo, Tarjeta, Vacio } from "../componentes/ui";
import { CifraAnimada } from "../graficos/CifraAnimada";
import { Dial } from "../graficos/Dial";
import { COLOR_ESTADO } from "../utilidades/estados";
import { LeyendaEstados, Tendencia } from "../graficos/Tendencia";
import { useSesion } from "../sesion/SesionContexto";
import { formatearHora, formatearNumero, hace } from "../utilidades/formato";
import { explicarResultado } from "../utilidades/resultado";
import "./Planta.css";

const INTERVALO_MS = 5000; // La vista se actualiza sola en menos de diez segundos.

/** Resultado vigente y tendencia: lo que el operador necesita para decidir el batch siguiente. */
export function Planta() {
  const { puede } = useSesion();
  const [observando, setObservando] = useState(false);

  const consulta = useQuery({
    queryKey: ["vigente"],
    queryFn: ({ signal }) => api<Vigente>("/monitoreo/vigente/", { senal: signal }),
    refetchInterval: INTERVALO_MS,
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
          <dd>{datos.lote ?? "Sin lote"}</dd>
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
      </dl>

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
                <button type="button" className="boton boton--secundario" onClick={() => setObservando(true)}>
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
              ? `${datos.cantidad_tendencia} de 20 disponibles para esta receta`
              : "Los 20 más recientes de la receta activa"
          }
          acciones={<LeyendaEstados />}
        >
          <Tendencia
            puntos={datos.tendencia}
            limiteMin={datos.bandas?.limite_min ?? null}
            limiteMax={datos.bandas?.limite_max ?? null}
          />
        </Tarjeta>
      )}

      {ultimo && (
        <DialogoObservacion
          abierto={observando}
          inspeccionId={ultimo.id}
          gatillo={ultimo.numero_gatillo}
          alCerrar={() => setObservando(false)}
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
