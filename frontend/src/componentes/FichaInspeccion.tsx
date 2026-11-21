import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ImageOff, MessageSquarePlus } from "lucide-react";
import { useEffect, useState } from "react";

import { api, ErrorApi } from "../api/cliente";
import type { DetalleInspeccion } from "../api/tipos";
import { explicarResultado } from "../utilidades/resultado";
import { useSesion } from "../sesion/SesionContexto";
import { formatearAngulo, formatearFechaHora, formatearNumero } from "../utilidades/formato";
import { EstadoInspeccion } from "./EstadoInspeccion";
import { useNotificar } from "./Notificaciones";
import { Aviso, Campo, Esqueleto } from "./ui";

/** Contenido del detalle de una inspección. Se usa en el panel lateral y en la página propia. */
export function FichaInspeccion({ detalle }: { detalle: DetalleInspeccion }) {
  const d = detalle;
  return (
    <>
      <section>
        <div className="fila" style={{ justifyContent: "space-between" }}>
          <span className="cifra__valor">{formatearAngulo(d.angulo_salida)}</span>
          <EstadoInspeccion estado={d.estado} grande />
        </div>
        <p className="texto-2" style={{ marginTop: 6, fontSize: "var(--t-13)" }}>
          {explicarResultado(d)}
        </p>
      </section>

      <section>
        <p className="seccion-titulo">Datos del registro</p>
        <dl className="datos">
          <div>
            <dt>Fecha y hora</dt>
            <dd>{formatearFechaHora(d.fecha_hora)}</dd>
          </div>
          <div>
            <dt>Turno</dt>
            <dd>{d.turno}</dd>
          </div>
          <div>
            <dt>Lote</dt>
            <dd>{d.lote}</dd>
          </div>
          <div>
            <dt>Receta</dt>
            <dd>
              {d.receta}
              {d.version_receta ? `, versión ${d.version_receta}` : ""}
            </dd>
          </div>
          <div>
            <dt>Tolerancia aplicada</dt>
            <dd>
              {d.limite_min_aplicado === null
                ? "Sin receta vigente"
                : `${formatearNumero(d.limite_min_aplicado, 1)}° a ${formatearNumero(d.limite_max_aplicado, 1)}°`}
            </dd>
          </div>
          <div>
            <dt>Confianza de la cámara</dt>
            <dd>
              Ángulo: {d.confianza_angulo || "sin dato"}, salida: {d.confianza_salida || "sin dato"}
            </dd>
          </div>
          <div>
            <dt>Operador</dt>
            <dd>{d.operador ?? "No registrado"}</dd>
          </div>
          <div>
            <dt>Origen</dt>
            <dd>{d.equipo ?? "No registrado"}</dd>
          </div>
        </dl>
        <p className="texto-tenue" style={{ marginTop: 12, fontSize: "var(--t-12)" }}>
          La tolerancia se copió al registrar: si la receta cambia después, este resultado conserva su criterio.
        </p>
      </section>

      <section>
        <p className="seccion-titulo">Imagen diagnóstica</p>
        <Evidencia detalle={d} />
      </section>

      {d.eventos.length > 0 && (
        <Aviso tipo="alerta">
          <strong>Alarma:</strong> {d.eventos.map((e) => e.mensaje).join("; ")}.
        </Aviso>
      )}

      <Observaciones detalle={d} />
    </>
  );
}

function Evidencia({ detalle }: { detalle: DetalleInspeccion }) {
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!detalle.evidencia.disponible) return;
    let objeto: string | null = null;
    const controlador = new AbortController();
    // La imagen se pide con la sesión y se muestra desde memoria: nunca queda una URL pública.
    fetch(`/api/v1/inspecciones/${detalle.id}/imagen/`, { credentials: "same-origin", signal: controlador.signal })
      .then(async (respuesta) => {
        if (!respuesta.ok) throw new Error((await respuesta.json()).detalle ?? "No se pudo cargar la imagen.");
        objeto = URL.createObjectURL(await respuesta.blob());
        setUrl(objeto);
      })
      .catch((e: Error) => e.name !== "AbortError" && setError(e.message));
    return () => {
      controlador.abort();
      if (objeto) URL.revokeObjectURL(objeto);
    };
  }, [detalle.id, detalle.evidencia.disponible]);

  if (!detalle.evidencia.disponible) {
    return (
      <div className="aviso">
        <ImageOff size={16} aria-hidden="true" />
        <div>{detalle.evidencia.mensaje}. El resultado se conserva completo.</div>
      </div>
    );
  }
  if (error) return <Aviso tipo="error">{error}</Aviso>;
  if (!url) return <Esqueleto alto={200} />;
  return <img className="evidencia-imagen" src={url} alt={`Imagen diagnóstica del gatillo ${detalle.numero_gatillo}`} />;
}

function Observaciones({ detalle }: { detalle: DetalleInspeccion }) {
  const { puede } = useSesion();
  const notificar = useNotificar();
  const clienteConsultas = useQueryClient();
  const [texto, setTexto] = useState("");
  const guardar = useMutation({
    mutationFn: () => api(`/inspecciones/${detalle.id}/observaciones/`, { metodo: "POST", cuerpo: { texto: texto.trim() } }),
    onSuccess: () => {
      setTexto("");
      notificar("Observación registrada");
      void clienteConsultas.invalidateQueries({ queryKey: ["inspeccion", detalle.id] });
    },
  });
  const error = guardar.error instanceof ErrorApi ? (guardar.error.campo("texto") ?? guardar.error.message) : undefined;

  return (
    <section>
      <p className="seccion-titulo">Observaciones</p>
      {detalle.observaciones.length === 0 ? (
        <p className="texto-tenue" style={{ fontSize: "var(--t-13)" }}>
          Sin observaciones.
        </p>
      ) : (
        <ul className="observaciones">
          {detalle.observaciones.map((o) => (
            <li key={o.id}>
              <span>
                {o.autor}, {formatearFechaHora(o.fecha_hora)}
              </span>
              {o.texto}
            </li>
          ))}
        </ul>
      )}
      {puede("registrar_observacion") && (
        <form
          className="pila"
          style={{ marginTop: 16 }}
          onSubmit={(e) => {
            e.preventDefault();
            guardar.mutate();
          }}
        >
          <Campo etiqueta="Agregar observación" error={error} ayuda="Se anexa al registro con su nombre; no lo modifica.">
            {(props) => (
              <textarea {...props} className="control" maxLength={500} value={texto} onChange={(e) => setTexto(e.target.value)} />
            )}
          </Campo>
          <div>
            <button type="submit" className="boton boton--secundario" disabled={guardar.isPending || texto.trim().length < 3}>
              <MessageSquarePlus size={16} aria-hidden="true" />
              Registrar observación
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
