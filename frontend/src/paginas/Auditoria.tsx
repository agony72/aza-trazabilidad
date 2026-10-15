import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "../api/cliente";
import type { Pagina, RegistroAuditoria } from "../api/tipos";
import { CabeceraPagina, Campo, Cargando, MensajeError, Paginacion, Vacio } from "../componentes/ui";
import { formatearFechaHora } from "../utilidades/formato";

const ACCIONES: [string, string][] = [
  ["", "Todas"],
  ["INICIO_SESION", "Inicio de sesión"],
  ["INTENTO_FALLIDO", "Intento fallido"],
  ["BLOQUEO_CUENTA", "Bloqueo de cuenta"],
  ["ACCESO_DENEGADO", "Acceso denegado"],
  ["ALTA", "Alta"],
  ["MODIFICACION", "Modificación"],
  ["DESACTIVACION", "Desactivación"],
  ["CAMBIO_ROL", "Cambio de rol"],
  ["NUEVA_VERSION", "Nueva versión de receta"],
  ["EXPORTACION", "Exportación"],
  ["CREDENCIAL_RECHAZADA", "Credencial de planta rechazada"],
  ["RETENCION", "Retención"],
];

function resumen(valor: unknown): string {
  if (valor === null || valor === undefined) return "";
  if (typeof valor !== "object") return String(valor);
  return Object.entries(valor as Record<string, unknown>)
    .map(([k, v]) => `${k}: ${typeof v === "object" ? JSON.stringify(v) : String(v)}`)
    .join(", ");
}

/** Bitácora de solo lectura. Consultarla también queda registrado. */
export function Auditoria() {
  const [filtros, setFiltros] = useState({ desde: "", hasta: "", usuario: "", accion: "" });
  const [usuario, setUsuario] = useState("");
  const [pagina, setPagina] = useState(1);

  const consulta = useQuery({
    queryKey: ["auditoria", filtros, pagina],
    queryFn: () => api<Pagina<RegistroAuditoria>>("/auditoria/", { parametros: { ...filtros, pagina } }),
    placeholderData: keepPreviousData,
  });

  const cambiar = (clave: keyof typeof filtros, valor: string) => {
    setPagina(1);
    setFiltros((f) => ({ ...f, [clave]: valor }));
  };

  return (
    <div className="pagina">
      <CabeceraPagina
        titulo="Bitácora de auditoría"
        descripcion="Registro inalterable de las acciones sensibles. Cada consulta a la bitácora también queda registrada."
      />
      <section className="tarjeta">
        <div className="filtros">
          <Campo etiqueta="Desde">
            {(p) => <input {...p} type="date" className="control" value={filtros.desde} onChange={(e) => cambiar("desde", e.target.value)} />}
          </Campo>
          <Campo etiqueta="Hasta">
            {(p) => <input {...p} type="date" className="control" value={filtros.hasta} onChange={(e) => cambiar("hasta", e.target.value)} />}
          </Campo>
          <Campo etiqueta="Usuario">
            {(p) => (
              <input
                {...p}
                className="control"
                maxLength={50}
                value={usuario}
                onChange={(e) => setUsuario(e.target.value)}
                onBlur={() => cambiar("usuario", usuario.trim().toLowerCase())}
                onKeyDown={(e) => e.key === "Enter" && cambiar("usuario", usuario.trim().toLowerCase())}
              />
            )}
          </Campo>
          <Campo etiqueta="Acción">
            {(p) => (
              <select {...p} className="control" value={filtros.accion} onChange={(e) => cambiar("accion", e.target.value)}>
                {ACCIONES.map(([valor, texto]) => (
                  <option key={valor} value={valor}>
                    {texto}
                  </option>
                ))}
              </select>
            )}
          </Campo>
        </div>
        <MensajeError error={consulta.error} />
        {consulta.isPending ? (
          <Cargando filas={8} />
        ) : !consulta.data?.resultados.length ? (
          <Vacio titulo="No hay registros para los filtros seleccionados" />
        ) : (
          <>
            <div className="tabla-contenedor" style={{ borderTop: "1px solid var(--borde)" }}>
              <table className="tabla">
                <thead>
                  <tr>
                    <th>Fecha y hora</th>
                    <th>Actor</th>
                    <th>Acción</th>
                    <th>Sobre</th>
                    <th>Detalle</th>
                  </tr>
                </thead>
                <tbody>
                  {consulta.data.resultados.map((r) => (
                    <tr key={r.id}>
                      <td className="nowrap tenue">{formatearFechaHora(r.fecha_hora)}</td>
                      <td>{r.usuario ?? (r.actor_descripcion || "Sistema")}</td>
                      <td>{r.accion_texto}</td>
                      <td className="tenue">
                        {r.entidad}
                        {r.id_entidad && ` ${r.id_entidad}`}
                      </td>
                      <td className="tenue" style={{ maxWidth: 420, padding: "10px 16px" }}>
                        {r.valor_anterior ? <div>Antes: {resumen(r.valor_anterior)}</div> : null}
                        {r.valor_nuevo ? <div>Después: {resumen(r.valor_nuevo)}</div> : null}
                        {r.detalle && <div>{r.detalle}</div>}
                        {r.origen_ip && <div>Desde {r.origen_ip}</div>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Paginacion pagina={consulta.data.pagina} paginas={consulta.data.paginas} total={consulta.data.total} alCambiar={setPagina} />
          </>
        )}
      </section>
    </div>
  );
}
