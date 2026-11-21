import { useQuery } from "@tanstack/react-query";
import { Download, FileSearch, Printer, Search } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { api, descargar, ErrorApi } from "../api/cliente";
import type { Expediente as DatosExpediente, Lote, Pagina } from "../api/tipos";
import { EstadoInspeccion } from "../componentes/EstadoInspeccion";
import { useNotificar } from "../componentes/Notificaciones";
import { Aviso, CabeceraPagina, Cargando, Tarjeta, Vacio } from "../componentes/ui";
import { useSesion } from "../sesion/SesionContexto";
import { formatearAngulo, formatearFecha, formatearFechaHora, formatearNumero } from "../utilidades/formato";
import { PanelInspeccion } from "./Historico";
import "./Expediente.css";

/** Expediente de lote: todas sus inspecciones con la tolerancia que regía en cada una. */
export function Expediente() {
  const { codigo } = useParams();
  const navegar = useNavigate();
  const [busqueda, setBusqueda] = useState(codigo ?? "");

  function buscar(evento: FormEvent) {
    evento.preventDefault();
    const limpio = busqueda.trim();
    if (limpio) void navegar(`/expediente/${encodeURIComponent(limpio)}`);
  }

  return (
    <div className="pagina">
      <CabeceraPagina
        titulo="Expediente de lote"
        descripcion="Reconstruye un lote completo con la tolerancia que regía en cada inspección, para responder un reclamo o una auditoría."
      />
      <form className="expediente__buscador no-imprimir" onSubmit={buscar} role="search">
        <Search size={16} aria-hidden="true" />
        <input
          className="expediente__entrada"
          aria-label="Código de lote"
          placeholder="Buscar por código de lote"
          maxLength={40}
          value={busqueda}
          onChange={(e) => setBusqueda(e.target.value)}
        />
        <button type="submit" className="boton boton--primario boton--chico">
          Buscar
        </button>
      </form>
      {codigo ? <Contenido codigo={codigo} /> : <LotesRecientes />}
    </div>
  );
}

function LotesRecientes() {
  const { puede } = useSesion();
  const lotes = useQuery({
    queryKey: ["lotes-recientes"],
    queryFn: () => api<Pagina<Lote>>("/lotes/", { parametros: { tamano: 8 } }),
    enabled: puede("consultar_lotes"),
  });
  if (!puede("consultar_lotes") || !lotes.data?.resultados.length) {
    return (
      <Tarjeta>
        <Vacio icono={FileSearch} titulo="Ingrese el código de un lote" />
      </Tarjeta>
    );
  }
  return (
    <Tarjeta titulo="Lotes recientes" sinMargen>
      <table className="tabla">
        <tbody>
          {lotes.data.resultados.map((lote) => (
            <tr key={lote.codigo}>
              <td>
                <Link to={`/expediente/${encodeURIComponent(lote.codigo)}`}>{lote.codigo}</Link>
              </td>
              <td className="tenue">{lote.receta}</td>
              <td className="tenue">Desde {formatearFecha(lote.fecha_inicio)}</td>
              <td className="num tenue">{lote.en_curso ? "En curso" : `${lote.total_batches} batches`}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Tarjeta>
  );
}

function Contenido({ codigo }: { codigo: string }) {
  const { puede } = useSesion();
  const notificar = useNotificar();
  const [seleccion, setSeleccion] = useState<number | null>(null);
  const consulta = useQuery({
    queryKey: ["expediente", codigo],
    queryFn: () => api<DatosExpediente>(`/expedientes/${encodeURIComponent(codigo)}/`),
    retry: false,
  });

  if (consulta.isPending) return <Cargando filas={6} />;
  if (consulta.isError) {
    const error = consulta.error as ErrorApi;
    return <Aviso tipo={error.estado === 404 ? "info" : "error"}>{error.message}</Aviso>;
  }
  const { lote, inspecciones } = consulta.data;
  const evaluadas = lote.aprobadas + lote.rechazadas;

  async function exportar() {
    try {
      await descargar(`/expedientes/${encodeURIComponent(codigo)}/exportar/`);
      notificar("Expediente descargado");
    } catch (error) {
      notificar(error instanceof ErrorApi ? error.message : "No se pudo exportar", "error");
    }
  }

  async function imprimir() {
    // La generación del documento queda en la bitácora antes de abrir la impresión; si no se registra, no se imprime.
    try {
      await api(`/expedientes/${encodeURIComponent(codigo)}/impresion/`, { metodo: "POST" });
    } catch (error) {
      notificar(error instanceof ErrorApi ? error.message : "No se pudo preparar la impresión", "error");
      return;
    }
    window.print();
  }

  return (
    <>
      <section className="tarjeta expediente__cabecera">
        <div>
          <p className="texto-tenue" style={{ fontSize: "var(--t-12)" }}>
            Lote {lote.en_curso ? "en curso" : "cerrado"}
          </p>
          <h2 className="expediente__codigo">{lote.codigo}</h2>
          <p className="texto-2" style={{ fontSize: "var(--t-13)" }}>
            {lote.receta}. {formatearFechaHora(lote.fecha_inicio)}
            {lote.fecha_termino ? ` a ${formatearFechaHora(lote.fecha_termino)}` : ""}
          </p>
        </div>
        <dl className="expediente__cifras">
          <div>
            <dt>Inspecciones</dt>
            <dd>{lote.total}</dd>
          </div>
          <div>
            <dt>Aprobación</dt>
            <dd>{evaluadas ? `${formatearNumero((100 * lote.aprobadas) / evaluadas, 1)} %` : "—"}</dd>
          </div>
          <div>
            <dt>Rechazos</dt>
            <dd>{lote.rechazadas}</dd>
          </div>
        </dl>
        {puede("exportar") && (
          <div className="fila no-imprimir">
            <button type="button" className="boton boton--secundario boton--chico" onClick={exportar}>
              <Download size={14} aria-hidden="true" />
              CSV
            </button>
            <button type="button" className="boton boton--secundario boton--chico" onClick={() => void imprimir()}>
              <Printer size={14} aria-hidden="true" />
              Imprimir
            </button>
          </div>
        )}
      </section>

      <Tarjeta titulo="Inspecciones" nota="En orden cronológico. La tolerancia es la que regía en cada una, no la actual." sinMargen>
        {inspecciones.length === 0 ? (
          <Vacio titulo="El lote aún no tiene inspecciones" />
        ) : (
          <div className="tabla-contenedor">
            <table className="tabla">
              <thead>
                <tr>
                  <th>Fecha y hora</th>
                  <th className="num">Gatillo</th>
                  <th className="num">Ángulo</th>
                  <th>Estado</th>
                  <th>Tolerancia aplicada</th>
                  <th>Notas</th>
                </tr>
              </thead>
              <tbody>
                {inspecciones.map((i) => (
                  <tr key={i.id} className="fila-accion" onClick={() => setSeleccion(i.id)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && setSeleccion(i.id)}>
                    <td className="nowrap">{formatearFechaHora(i.fecha_hora)}</td>
                    <td className="num tenue">{i.numero_gatillo}</td>
                    <td className="num">{formatearAngulo(i.angulo_salida, 1)}</td>
                    <td>
                      <EstadoInspeccion estado={i.estado} />
                    </td>
                    <td className="tenue nowrap">
                      {i.limite_min_aplicado === null
                        ? "Sin receta"
                        : `${formatearNumero(i.limite_min_aplicado, 0)}° a ${formatearNumero(i.limite_max_aplicado, 0)}° (v${i.version_receta})`}
                    </td>
                    <td className="tenue">
                      {[
                        i.observaciones.length ? `${i.observaciones.length} observación${i.observaciones.length > 1 ? "es" : ""}` : "",
                        i.eventos.length ? "alarma" : "",
                        !i.evidencia.disponible && i.evidencia.mensaje?.startsWith("Evidencia visual no disponible") ? "imagen eliminada" : "",
                      ]
                        .filter(Boolean)
                        .join(", ") || "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Tarjeta>
      <PanelInspeccion id={seleccion} alCerrar={() => setSeleccion(null)} />
    </>
  );
}
