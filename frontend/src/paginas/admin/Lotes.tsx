import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { api, ErrorApi } from "../../api/cliente";
import { useCatalogos } from "../../api/consultas";
import type { Lote, Pagina } from "../../api/tipos";
import { useNotificar } from "../../componentes/Notificaciones";
import { Aviso, CabeceraPagina, Campo, Cargando, Dialogo, MensajeError, Paginacion, Vacio } from "../../componentes/ui";
import { useSesion } from "../../sesion/SesionContexto";
import { formatearFechaHora } from "../../utilidades/formato";
import { useValorDiferido } from "../../utilidades/useValorDiferido";

/** Lotes de producción. El supervisor consulta; el administrador registra y cierra. */
export function Lotes() {
  const { puede } = useSesion();
  const notificar = useNotificar();
  const clienteConsultas = useQueryClient();
  const [pagina, setPagina] = useState(1);
  const [codigo, setCodigo] = useState("");
  const codigoDiferido = useValorDiferido(codigo);
  const [creando, setCreando] = useState(false);
  const [cerrando, setCerrando] = useState<Lote | null>(null);
  const admin = puede("administrar_lotes");

  const lotes = useQuery({
    queryKey: ["lotes", pagina, codigoDiferido],
    queryFn: () => api<Pagina<Lote>>("/lotes/", { parametros: { pagina, codigo: codigoDiferido.trim() } }),
    placeholderData: keepPreviousData,
  });

  // Cerrar fija la fecha de término; desde ahí el lote ya no acepta inspecciones nuevas.
  const cerrar = useMutation({
    mutationFn: (lote: Lote) => api(`/lotes/${lote.id}/cerrar/`, { metodo: "POST" }),
    onSuccess: () => {
      notificar("Lote cerrado");
      setCerrando(null);
      void clienteConsultas.invalidateQueries({ queryKey: ["lotes"] });
    },
  });

  return (
    <div className="pagina">
      <CabeceraPagina
        titulo="Lotes de producción"
        descripcion="Cada lote se produce con una receta. Sus batches se crean solos cuando llegan resultados desde la planta."
        acciones={
          admin && (
            <button type="button" className="boton boton--primario" onClick={() => setCreando(true)}>
              <Plus size={16} aria-hidden="true" />
              Registrar lote
            </button>
          )
        }
      />
      <div className="tarjeta tarjeta__cuerpo">
        <Campo etiqueta="Buscar por código">
          {(p) => (
            <input {...p} className="control" type="search" maxLength={40} value={codigo}
              onChange={(e) => { setCodigo(e.target.value); setPagina(1); }} />
          )}
        </Campo>
      </div>
      <MensajeError error={lotes.error} />
      <section className="tarjeta">
        {lotes.isPending ? (
          <Cargando />
        ) : !lotes.data?.resultados.length ? (
          <Vacio titulo="No hay lotes que coincidan" />
        ) : (
          <>
            <div className="tabla-contenedor">
              <table className="tabla">
                <thead>
                  <tr>
                    <th>Código</th>
                    <th>Receta</th>
                    <th>Inicio</th>
                    <th>Término</th>
                    <th className="num">Batches</th>
                    <th>Acciones</th>
                  </tr>
                </thead>
                <tbody>
                  {lotes.data.resultados.map((l) => (
                    <tr key={l.id}>
                      <td><strong>{l.codigo}</strong></td>
                      <td>{l.receta}</td>
                      <td className="tenue nowrap">{formatearFechaHora(l.fecha_inicio)}</td>
                      <td className="tenue">{l.en_curso ? "En curso" : formatearFechaHora(l.fecha_termino)}</td>
                      <td className="num">{l.total_batches}</td>
                      <td>
                        <div className="fila" style={{ gap: 4 }}>
                          {puede("expediente_lote") && (
                            <Link className="boton boton--fantasma boton--chico" to={`/expediente/${encodeURIComponent(l.codigo)}`}>
                              Expediente
                            </Link>
                          )}
                          {admin && l.en_curso && (
                            <button type="button" className="boton boton--fantasma boton--chico" onClick={() => setCerrando(l)}>
                              Cerrar lote
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Paginacion pagina={lotes.data.pagina} paginas={lotes.data.paginas} total={lotes.data.total} alCambiar={setPagina} />
          </>
        )}
      </section>

      <DialogoNuevoLote abierto={creando} alCerrar={() => setCreando(false)} />
      <Dialogo
        abierto={cerrando !== null}
        titulo={`Cerrar el lote ${cerrando?.codigo ?? ""}`}
        alCerrar={() => setCerrando(null)}
        acciones={
          <>
            <button type="button" className="boton boton--secundario" onClick={() => setCerrando(null)}>Cancelar</button>
            <button type="button" className="boton boton--primario" onClick={() => cerrando && cerrar.mutate(cerrando)}>Cerrar lote</button>
          </>
        }
      >
        <p>El lote queda con fecha de término ahora. Sus inspecciones se conservan.</p>
        <MensajeError error={cerrar.error} />
      </Dialogo>
    </div>
  );
}

function DialogoNuevoLote({ abierto, alCerrar }: { abierto: boolean; alCerrar: () => void }) {
  const catalogos = useCatalogos();
  const notificar = useNotificar();
  const clienteConsultas = useQueryClient();
  const [datos, setDatos] = useState({ codigo: "", receta: "", observacion: "" });
  const crear = useMutation({
    mutationFn: () => api("/lotes/", { metodo: "POST", cuerpo: { ...datos, receta: Number(datos.receta) } }),
    onSuccess: () => {
      notificar("Lote registrado");
      void clienteConsultas.invalidateQueries({ queryKey: ["lotes"] });
      cerrar();
    },
  });
  function cerrar() {
    setDatos({ codigo: "", receta: "", observacion: "" });
    crear.reset();
    alCerrar();
  }
  const error = crear.error instanceof ErrorApi ? crear.error : null;
  return (
    <Dialogo
      abierto={abierto}
      titulo="Registrar lote"
      alCerrar={cerrar}
      acciones={
        <>
          <button type="button" className="boton boton--secundario" onClick={cerrar}>Cancelar</button>
          <button type="button" className="boton boton--primario" disabled={!datos.codigo || !datos.receta || crear.isPending}
            onClick={() => crear.mutate()}>Registrar lote</button>
        </>
      }
    >
      <Campo etiqueta="Código de lote" ayuda="Letras, números, punto o guion. Ej.: L-2610-012" error={error?.campo("codigo")}>
        {(p) => <input {...p} className="control" maxLength={40} value={datos.codigo} onChange={(e) => setDatos({ ...datos, codigo: e.target.value })} />}
      </Campo>
      <Campo etiqueta="Receta" error={error?.campo("receta")}>
        {(p) => (
          <select {...p} className="control" value={datos.receta} onChange={(e) => setDatos({ ...datos, receta: e.target.value })}>
            <option value="">Seleccione una receta</option>
            {catalogos.data?.recetas.filter((r) => r.activa).map((r) => <option key={r.id} value={r.id}>{r.nombre}</option>)}
          </select>
        )}
      </Campo>
      <Campo etiqueta="Observación (opcional)">
        {(p) => <input {...p} className="control" maxLength={200} value={datos.observacion} onChange={(e) => setDatos({ ...datos, observacion: e.target.value })} />}
      </Campo>
      <p className="texto-tenue">El lote parte ahora: si hay uno en curso, se cierra en ese mismo momento.</p>
      {error && !Object.keys(error.errores).length && <Aviso tipo="error">{error.message}</Aviso>}
    </Dialogo>
  );
}
