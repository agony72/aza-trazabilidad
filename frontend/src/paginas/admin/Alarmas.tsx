import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "../../api/cliente";
import type { Evento, Pagina, ReglaAlarma } from "../../api/tipos";
import { useNotificar } from "../../componentes/Notificaciones";
import { CabeceraPagina, Cargando, MensajeError, Vacio } from "../../componentes/ui";
import { formatearFechaHora } from "../../utilidades/formato";

const SEVERIDADES = ["BAJA", "MEDIA", "ALTA", "CRITICA"];

/** Reglas de alarma. Una regla no se borra: se suspende para no perder sus eventos. */
export function Alarmas() {
  const notificar = useNotificar();
  const clienteConsultas = useQueryClient();
  const reglas = useQuery({ queryKey: ["reglas"], queryFn: () => api<Pagina<ReglaAlarma>>("/alarmas/reglas/") });
  const eventos = useQuery({
    queryKey: ["eventos"],
    queryFn: () => api<Pagina<Evento>>("/alarmas/eventos/", { parametros: { tamano: 15 } }),
  });
  const [borradores, setBorradores] = useState<Record<number, Partial<ReglaAlarma>>>({});

  const guardar = useMutation({
    mutationFn: async ({ id, cambios }: { id: number; cambios: Partial<ReglaAlarma> }) => {
      await api(`/alarmas/reglas/${id}/`, { metodo: "PATCH", cuerpo: cambios });
      return id;
    },
    onSuccess: (id) => {
      notificar("Regla actualizada");
      setBorradores((actual) => {
        const siguiente = { ...actual };
        delete siguiente[id];
        return siguiente;
      });
      void clienteConsultas.invalidateQueries({ queryKey: ["reglas"] });
    },
    onError: () => notificar("No se pudo guardar la regla", "error"),
  });

  const editar = (id: number, cambios: Partial<ReglaAlarma>) =>
    setBorradores((actual) => ({ ...actual, [id]: { ...actual[id], ...cambios } }));

  return (
    <div className="pagina">
      <CabeceraPagina
        titulo="Reglas de alarma"
        descripcion="El parámetro es la cantidad de inspecciones consecutivas que dispara la regla. Cada cambio queda en la bitácora."
      />
      <MensajeError error={reglas.error ?? guardar.error} />
      <section className="tarjeta">
        {reglas.isPending ? (
          <Cargando />
        ) : (
          <div className="tabla-contenedor">
            <table className="tabla">
              <thead>
                <tr>
                  <th>Regla</th>
                  <th>Condición</th>
                  <th className="num">Parámetro</th>
                  <th>Severidad</th>
                  <th>Activa</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {reglas.data?.resultados.map((r) => {
                  const b = { ...r, ...borradores[r.id] };
                  const cambiado = Boolean(borradores[r.id]);
                  return (
                    <tr key={r.id}>
                      <td><strong>{r.nombre}</strong></td>
                      <td className="tenue">{r.tipo_texto}</td>
                      <td className="num">
                        <input className="control" style={{ width: 80 }} type="number" min={2} max={50}
                          aria-label={`Parámetro de ${r.nombre}`} value={b.parametro}
                          onChange={(e) => editar(r.id, { parametro: Number(e.target.value) })} />
                      </td>
                      <td>
                        <select className="control" style={{ minWidth: 104 }} aria-label={`Severidad de ${r.nombre}`} value={b.severidad}
                          onChange={(e) => editar(r.id, { severidad: e.target.value })}>
                          {SEVERIDADES.map((s) => <option key={s} value={s}>{s.charAt(0) + s.slice(1).toLowerCase()}</option>)}
                        </select>
                      </td>
                      <td>
                        <label className="interruptor">
                          <input type="checkbox" checked={b.activa} onChange={(e) => editar(r.id, { activa: e.target.checked })} />
                          {b.activa ? "Activa" : "Suspendida"}
                        </label>
                      </td>
                      <td>
                        {cambiado && (
                          <button
                            type="button"
                            className="boton boton--primario boton--chico"
                            disabled={guardar.isPending}
                            onClick={() => guardar.mutate({ id: r.id, cambios: borradores[r.id] ?? {} })}
                          >
                            Guardar
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="tarjeta">
        <div className="tarjeta__cabecera">
          <h2>Eventos recientes</h2>
        </div>
        {eventos.isPending ? (
          <Cargando />
        ) : !eventos.data?.resultados.length ? (
          <Vacio titulo="Aún no se generan eventos" />
        ) : (
          <div className="tabla-contenedor">
            <table className="tabla">
              <thead>
                <tr>
                  <th>Fecha y hora</th>
                  <th>Mensaje</th>
                  <th>Lote</th>
                  <th>Severidad</th>
                  <th>Atención</th>
                </tr>
              </thead>
              <tbody>
                {eventos.data.resultados.map((e) => (
                  <tr key={e.id}>
                    <td className="tenue nowrap">{formatearFechaHora(e.fecha_hora)}</td>
                    <td>{e.mensaje}</td>
                    <td className="nowrap">{e.lote ?? "—"}</td>
                    <td className="nowrap">
                      <span className="fila" style={{ gap: 8 }}>
                        <span className={`punto punto--${e.severidad === "ALTA" || e.severidad === "CRITICA" ? "mal" : "aviso"}`} />
                        {e.severidad.charAt(0) + e.severidad.slice(1).toLowerCase()}
                      </span>
                    </td>
                    <td className="tenue">{e.atendido ? `Atendido por ${e.atendido_por ?? "—"}` : "Pendiente"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
