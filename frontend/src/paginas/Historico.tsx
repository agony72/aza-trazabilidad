import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Download, SearchX } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router";

import { api, descargar, ErrorApi } from "../api/cliente";
import { useCatalogos } from "../api/consultas";
import type { DetalleInspeccion, Estado, HistoricoRespuesta } from "../api/tipos";
import { EstadoInspeccion } from "../componentes/EstadoInspeccion";
import { FichaInspeccion } from "../componentes/FichaInspeccion";
import { useNotificar } from "../componentes/Notificaciones";
import { Aviso, Cajon, CabeceraPagina, Campo, Cargando, MensajeError, Paginacion, Vacio } from "../componentes/ui";
import { useSesion } from "../sesion/SesionContexto";
import { textoEstado } from "../utilidades/estados";
import { formatearAngulo, formatearFechaHora } from "../utilidades/formato";

const MSG_FECHAS = "La fecha de inicio no puede ser posterior a la de término";
const ESTADOS: Estado[] = ["APROBADO", "RECHAZADO", "NO_CONCLUYENTE", "SIN_RECETA"];

/** Histórico con cinco filtros combinables. Los filtros viven en la URL. */
export function Historico() {
  const { puede } = useSesion();
  const notificar = useNotificar();
  const catalogos = useCatalogos();
  const [parametros, setParametros] = useSearchParams();
  const [lote, setLote] = useState(parametros.get("lote") ?? "");
  const [seleccion, setSeleccion] = useState<number | null>(null);
  const [exportando, setExportando] = useState(false);

  const filtros = {
    desde: parametros.get("desde") ?? "",
    hasta: parametros.get("hasta") ?? "",
    lote: parametros.get("lote") ?? "",
    receta: parametros.get("receta") ?? "",
    turno: parametros.get("turno") ?? "",
    estado: parametros.getAll("estado"),
  };
  const errorFechas = filtros.desde && filtros.hasta && filtros.desde > filtros.hasta ? MSG_FECHAS : null;
  const pagina = Number(parametros.get("pagina") ?? "1") || 1;

  // El código de lote se aplica al dejar de escribir, no en cada tecla.
  useEffect(() => {
    const espera = window.setTimeout(() => {
      if (lote.trim() !== (parametros.get("lote") ?? "")) cambiar("lote", lote.trim());
    }, 400);
    return () => window.clearTimeout(espera);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lote]);

  function cambiar(clave: string, valor: string | string[]) {
    const nuevos = new URLSearchParams(parametros);
    nuevos.delete(clave);
    nuevos.delete("pagina");
    if (Array.isArray(valor)) valor.forEach((v) => nuevos.append(clave, v));
    else if (valor) nuevos.set(clave, valor);
    setParametros(nuevos, { replace: true });
  }

  // La clave de la consulta es la URL completa, así volver atrás en el navegador recupera la búsqueda anterior.
  // Si el usuario cambia un filtro antes de que responda, signal cancela la petición vieja.
  const consulta = useQuery({
    queryKey: ["historico", parametros.toString()],
    queryFn: ({ signal }) => api<HistoricoRespuesta>("/inspecciones/", { parametros: { ...filtros, pagina }, senal: signal }),
    placeholderData: keepPreviousData,
    enabled: !errorFechas,
  });

  async function exportar() {
    setExportando(true);
    try {
      await descargar("/inspecciones/exportar/", filtros);
      notificar("Exportación descargada");
    } catch (error) {
      notificar(error instanceof ErrorApi ? error.message : "No se pudo exportar", "error");
    } finally {
      setExportando(false);
    }
  }

  const datos = consulta.data;
  const hayFiltros = parametros.toString().replace(/&?pagina=\d+/, "") !== "";

  return (
    <div className="pagina">
      <CabeceraPagina
        titulo="Histórico de inspecciones"
        descripcion={
          errorFechas
            ? "Revise el rango de fechas para ver resultados."
            : datos?.filtro_por_defecto
              ? "Sin filtros se muestran los últimos 7 días."
              : `${datos?.total.toLocaleString("es-CL") ?? "…"} inspecciones con los filtros aplicados.`
        }
        acciones={
          puede("exportar") && (
            <button type="button" className="boton boton--secundario" onClick={exportar} disabled={exportando || !datos?.total}>
              <Download size={16} aria-hidden="true" />
              {exportando ? "Exportando…" : "Exportar CSV"}
            </button>
          )
        }
      />

      <section className="tarjeta">
        <div className="filtros" role="search" aria-label="Filtros del histórico">
          <Campo etiqueta="Desde" error={errorFechas ?? undefined}>
            {(p) => <input {...p} type="date" className="control" value={filtros.desde} onChange={(e) => cambiar("desde", e.target.value)} />}
          </Campo>
          <Campo etiqueta="Hasta">
            {(p) => <input {...p} type="date" className="control" value={filtros.hasta} onChange={(e) => cambiar("hasta", e.target.value)} />}
          </Campo>
          <Campo etiqueta="Lote">
            {(p) => <input {...p} className="control" placeholder="Código" maxLength={40} value={lote} onChange={(e) => setLote(e.target.value)} />}
          </Campo>
          <Campo etiqueta="Receta">
            {(p) => (
              <select {...p} className="control" value={filtros.receta} onChange={(e) => cambiar("receta", e.target.value)}>
                <option value="">Todas</option>
                {catalogos.data?.recetas.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.nombre}
                  </option>
                ))}
              </select>
            )}
          </Campo>
          <Campo etiqueta="Turno">
            {(p) => (
              <select {...p} className="control" value={filtros.turno} onChange={(e) => cambiar("turno", e.target.value)}>
                <option value="">Todos</option>
                {catalogos.data?.turnos.map((t) => (
                  <option key={t} value={t}>
                    Turno {t}
                  </option>
                ))}
              </select>
            )}
          </Campo>
        </div>
        <div className="filtros" style={{ paddingTop: 0 }}>
          <div className="fichas" role="group" aria-label="Estado">
            {ESTADOS.map((estado) => {
              const activo = filtros.estado.includes(estado);
              return (
                <button
                  key={estado}
                  type="button"
                  className="ficha"
                  aria-pressed={activo}
                  onClick={() => cambiar("estado", activo ? filtros.estado.filter((e) => e !== estado) : [...filtros.estado, estado])}
                >
                  {textoEstado(estado)}
                </button>
              );
            })}
          </div>
          {hayFiltros && (
            <button
              type="button"
              className="boton boton--fantasma boton--chico filtros__acciones"
              onClick={() => {
                setLote("");
                setParametros(new URLSearchParams(), { replace: true });
              }}
            >
              Quitar filtros
            </button>
          )}
        </div>

        <MensajeError error={consulta.error} />
        {/* Con el rango de fechas al revés la consulta no se envía; sin esto quedaba cargando para siempre. */}
        {errorFechas ? (
          <Vacio icono={SearchX} titulo="El rango de fechas no es válido">
            Corrija las fechas de arriba y los resultados aparecen solos.
          </Vacio>
        ) : consulta.isPending ? (
          <Cargando filas={8} />
        ) : !datos || datos.total === 0 ? (
          <Vacio icono={SearchX} titulo="No hay inspecciones que cumplan los filtros seleccionados">
            Los filtros se mantienen para que pueda ajustarlos.
          </Vacio>
        ) : (
          <>
            <div className="tabla-contenedor" style={{ borderTop: "1px solid var(--borde)" }}>
              <table className="tabla">
                <thead>
                  <tr>
                    <th>Fecha y hora</th>
                    <th className="num">Gatillo</th>
                    <th>Lote</th>
                    <th>Receta</th>
                    <th className="num">Ángulo</th>
                    <th>Estado</th>
                  </tr>
                </thead>
                <tbody style={{ opacity: consulta.isFetching ? 0.6 : 1, transition: "opacity 120ms" }}>
                  {datos.resultados.map((fila) => (
                    <tr
                      key={fila.id}
                      className="fila-accion"
                      tabIndex={0}
                      aria-selected={seleccion === fila.id}
                      onClick={() => setSeleccion(fila.id)}
                      onKeyDown={(e) => e.key === "Enter" && setSeleccion(fila.id)}
                    >
                      <td className="nowrap">{formatearFechaHora(fila.fecha_hora)}</td>
                      <td className="num tenue">{fila.numero_gatillo}</td>
                      <td className="nowrap">{fila.lote}</td>
                      <td className="tenue">{fila.receta}</td>
                      <td className="num">{formatearAngulo(fila.angulo_salida, 1)}</td>
                      <td>
                        <EstadoInspeccion estado={fila.estado} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Paginacion
              pagina={datos.pagina}
              paginas={datos.paginas}
              total={datos.total}
              alCambiar={(nueva) => {
                const siguientes = new URLSearchParams(parametros);
                siguientes.set("pagina", String(nueva));
                setParametros(siguientes);
              }}
            />
          </>
        )}
      </section>

      <PanelInspeccion id={seleccion} alCerrar={() => setSeleccion(null)} />
    </div>
  );
}

export function PanelInspeccion({ id, alCerrar }: { id: number | null; alCerrar: () => void }) {
  const detalle = useQuery({
    queryKey: ["inspeccion", id],
    queryFn: () => api<DetalleInspeccion>(`/inspecciones/${id}/`),
    enabled: id !== null,
  });
  const d = detalle.data;
  return (
    <Cajon
      abierto={id !== null}
      titulo={d ? `Gatillo ${d.numero_gatillo}` : "Inspección"}
      subtitulo={d ? `Lote ${d.lote}` : undefined}
      alCerrar={alCerrar}
      pie={
        id !== null && (
          <Link className="boton boton--secundario" to={`/inspecciones/${id}`}>
            Abrir ficha completa
          </Link>
        )
      }
    >
      {detalle.isError ? <Aviso tipo="error">{(detalle.error as Error).message}</Aviso> : d ? <FichaInspeccion detalle={d} /> : <Cargando />}
    </Cajon>
  );
}
