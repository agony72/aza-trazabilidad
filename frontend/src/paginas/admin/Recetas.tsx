import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, SlidersHorizontal } from "lucide-react";
import { useState } from "react";

import { api, ErrorApi } from "../../api/cliente";
import type { Pagina, Receta } from "../../api/tipos";
import { useNotificar } from "../../componentes/Notificaciones";
import { Aviso, CabeceraPagina, Campo, Cargando, Dialogo, MensajeError, Vacio } from "../../componentes/ui";
import { useSesion } from "../../sesion/SesionContexto";
import { formatearFecha, formatearNumero } from "../../utilidades/formato";

const MSG_MIN_MAYOR = "El límite mínimo debe ser menor que el máximo";
const MSG_RANGO = "Los límites deben estar entre 0 y 360 grados";

function toleranciaTexto(v: { limite_min: number; limite_max: number } | null | undefined, decimales = 0): string {
  if (!v) return "Sin versión";
  return formatearNumero(v.limite_min, decimales) + "° a " + formatearNumero(v.limite_max, decimales) + "°";
}

/** Acepta coma decimal y espacios alrededor, como se escribe a mano. */
function aGrados(texto: string): string {
  return texto.trim().replace(",", ".");
}

function validarLimites(minimo: string, maximo: string): string | null {
  const textoMin = aGrados(minimo);
  const textoMax = aGrados(maximo);
  const a = Number(textoMin);
  const b = Number(textoMax);
  if (textoMin === "" || textoMax === "" || Number.isNaN(a) || Number.isNaN(b)) return "Ingrese ambos límites en grados";
  if (a < 0 || a > 360 || b < 0 || b > 360) return MSG_RANGO;
  if (a >= b) return MSG_MIN_MAYOR;
  return null;
}

/** El administrador crea y versiona; el supervisor consulta. */
export function Recetas() {
  const { puede } = useSesion();
  const [seleccion, setSeleccion] = useState<number | null>(null);
  const [creando, setCreando] = useState(false);
  const recetas = useQuery({
    queryKey: ["recetas"],
    queryFn: () => api<Pagina<Receta>>("/recetas/", { parametros: { tamano: 100 } }),
  });
  const admin = puede("administrar_recetas");
  const lista = recetas.data?.resultados ?? [];
  const actual = seleccion ?? lista[0]?.id ?? null;

  return (
    <div className="pagina">
      <CabeceraPagina
        titulo="Recetas y tolerancias"
        descripcion="Cambiar una tolerancia crea una versión nueva. Las inspecciones anteriores conservan el criterio con que se evaluaron."
        acciones={
          admin && (
            <button type="button" className="boton boton--primario" onClick={() => setCreando(true)}>
              <Plus size={16} aria-hidden="true" />
              Nueva receta
            </button>
          )
        }
      />
      <MensajeError error={recetas.error} />
      <div className="maestro-detalle">
        <section className="tarjeta">
          {recetas.isPending ? (
            <Cargando />
          ) : !lista.length ? (
            <Vacio titulo="Aún no hay recetas" />
          ) : (
            <ul className="lista-seleccion">
              {lista.map((r) => (
                <li key={r.id}>
                  <button type="button" aria-pressed={actual === r.id} onClick={() => setSeleccion(r.id)}>
                    <span className="lista-seleccion__principal">
                      <strong>{r.nombre}</strong>
                      <span>{r.activa ? r.descripcion || "Sin descripción" : "Desactivada"}</span>
                    </span>
                    <span className="lista-seleccion__dato">{toleranciaTexto(r.version_vigente)}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
        {actual ? (
          <DetalleReceta id={actual} admin={admin} />
        ) : (
          <section className="tarjeta">
            <Vacio titulo="Seleccione una receta" />
          </section>
        )}
      </div>
      <DialogoNuevaReceta abierto={creando} alCerrar={() => setCreando(false)} alCrear={setSeleccion} />
    </div>
  );
}

function DetalleReceta({ id, admin }: { id: number; admin: boolean }) {
  const clienteConsultas = useQueryClient();
  const notificar = useNotificar();
  const [versionando, setVersionando] = useState(false);
  const [confirmarBaja, setConfirmarBaja] = useState(false);
  const receta = useQuery({ queryKey: ["receta", id], queryFn: () => api<Receta>(`/recetas/${id}/`) });

  const cambiarEstado = useMutation({
    mutationFn: async (activa: boolean) => {
      await api(`/recetas/${id}/${activa ? "reactivar" : "desactivar"}/`, { metodo: "POST" });
      return activa;
    },
    onSuccess: (activa) => {
      notificar(activa ? "Receta reactivada" : "Receta desactivada");
      setConfirmarBaja(false);
      void clienteConsultas.invalidateQueries({ queryKey: ["recetas"] });
      void clienteConsultas.invalidateQueries({ queryKey: ["receta", id] });
    },
  });

  if (receta.isPending) return <section className="tarjeta"><Cargando /></section>;
  if (receta.isError) return <MensajeError error={receta.error} />;
  const r = receta.data;
  const vigente = r.versiones?.find((v) => v.vigente);

  return (
    <section className="tarjeta">
      <div className="tarjeta__cabecera">
        <div>
          <h2>{r.nombre}</h2>
          <p>{r.descripcion || "Sin descripción"}</p>
        </div>
        {admin && (
          <div className="fila">
            {r.activa && (
              <button type="button" className="boton boton--primario boton--chico" onClick={() => setVersionando(true)}>
                <SlidersHorizontal size={14} aria-hidden="true" />
                Ajustar tolerancia
              </button>
            )}
            {r.activa ? (
              <button type="button" className="boton boton--peligro boton--chico" onClick={() => setConfirmarBaja(true)}>
                Desactivar
              </button>
            ) : (
              <button type="button" className="boton boton--secundario boton--chico" onClick={() => cambiarEstado.mutate(true)}>
                Reactivar
              </button>
            )}
          </div>
        )}
      </div>
      <div className="tarjeta__cuerpo pila" style={{ gap: 24 }}>
        <div>
          <p className="texto-tenue" style={{ fontSize: "var(--t-12)" }}>
            Tolerancia vigente
          </p>
          <p className="cifra__valor">{vigente ? toleranciaTexto(vigente, 1) : "Sin versión vigente"}</p>
          {vigente && (
            <p className="texto-2" style={{ fontSize: "var(--t-13)" }}>
              Versión {vigente.numero_version}, desde el {formatearFecha(vigente.vigente_desde)}. Cambiarla crea una
              versión nueva.
            </p>
          )}
        </div>
        <div>
          <p className="seccion-titulo">Historial de versiones</p>
          <ol className="linea-tiempo">
            {r.versiones?.map((v) => (
              <li key={v.id} data-vigente={v.vigente}>
                <span className="linea-tiempo__marca" aria-hidden="true" />
                <div>
                  <strong>
                    Versión {v.numero_version}: {toleranciaTexto(v, 1)}
                    {v.vigente && <span className="linea-tiempo__vigente">vigente</span>}
                  </strong>
                  <span>
                    {formatearFecha(v.vigente_desde)}
                    {v.vigente_hasta ? " al " + formatearFecha(v.vigente_hasta) : " en adelante"}.{" "}
                    {v.inspecciones_evaluadas ?? 0} inspecciones evaluadas. Creada por {v.autor}.
                  </span>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </div>
      <DialogoNuevaVersion abierto={versionando} receta={r} alCerrar={() => setVersionando(false)} />
      <Dialogo
        abierto={confirmarBaja}
        titulo={`Desactivar ${r.nombre}`}
        alCerrar={() => setConfirmarBaja(false)}
        acciones={
          <>
            <button type="button" className="boton boton--secundario" onClick={() => setConfirmarBaja(false)}>
              Cancelar
            </button>
            <button type="button" className="boton boton--peligro" onClick={() => cambiarEstado.mutate(false)}>
              Desactivar receta
            </button>
          </>
        }
      >
        <p>
          La receta no se elimina: conserva su historial y sus inspecciones. Mientras esté desactivada no podrá usarse
          en lotes nuevos.
        </p>
        <MensajeError error={cambiarEstado.error} />
      </Dialogo>
    </section>
  );
}

function DialogoNuevaVersion({ abierto, receta, alCerrar }: { abierto: boolean; receta: Receta; alCerrar: () => void }) {
  const clienteConsultas = useQueryClient();
  const notificar = useNotificar();
  const [minimo, setMinimo] = useState("");
  const [maximo, setMaximo] = useState("");
  const [paso, setPaso] = useState<"editar" | "confirmar">("editar");
  const [errorLocal, setErrorLocal] = useState<string | null>(null);

  const impacto = useQuery({
    queryKey: ["impacto", receta.id],
    queryFn: () => api<{ version_vigente: number | null; inspecciones_evaluadas: number }>(`/recetas/${receta.id}/impacto/`),
    enabled: abierto && paso === "confirmar",
  });

  const guardar = useMutation({
    mutationFn: () =>
      api(`/recetas/${receta.id}/nueva-version/`, {
        metodo: "POST",
        cuerpo: { limite_min: aGrados(minimo), limite_max: aGrados(maximo) },
      }),
    onSuccess: () => {
      notificar("Nueva versión de la receta creada");
      void clienteConsultas.invalidateQueries({ queryKey: ["recetas"] });
      void clienteConsultas.invalidateQueries({ queryKey: ["receta", receta.id] });
      cerrar();
    },
  });

  function cerrar() {
    setMinimo("");
    setMaximo("");
    setPaso("editar");
    setErrorLocal(null);
    guardar.reset();
    alCerrar();
  }

  function continuar() {
    const error = validarLimites(minimo, maximo);
    setErrorLocal(error);
    if (!error) setPaso("confirmar");
  }

  return (
    <Dialogo
      abierto={abierto}
      titulo={`Ajustar tolerancia de ${receta.nombre}`}
      alCerrar={cerrar}
      acciones={
        paso === "editar" ? (
          <>
            <button type="button" className="boton boton--secundario" onClick={cerrar}>Cancelar</button>
            <button type="button" className="boton boton--primario" onClick={continuar}>Continuar</button>
          </>
        ) : (
          <>
            <button type="button" className="boton boton--secundario" onClick={() => setPaso("editar")}>Volver</button>
            <button type="button" className="boton boton--primario" disabled={guardar.isPending || impacto.isPending}
              onClick={() => guardar.mutate()}>
              Crear versión nueva
            </button>
          </>
        )
      }
    >
      {paso === "editar" ? (
        <>
          <p className="texto-tenue">
            Vigente hoy: {receta.version_vigente
              ? `${formatearNumero(receta.version_vigente.limite_min)}° a ${formatearNumero(receta.version_vigente.limite_max)}°`
              : "sin versión"}.
          </p>
          <div className="rejilla-campos">
            <Campo etiqueta="Límite mínimo (°)" error={errorLocal ?? undefined}>
              {(p) => <input {...p} className="control" inputMode="decimal" value={minimo} onChange={(e) => setMinimo(e.target.value)} />}
            </Campo>
            <Campo etiqueta="Límite máximo (°)">
              {(p) => <input {...p} className="control" inputMode="decimal" value={maximo} onChange={(e) => setMaximo(e.target.value)} />}
            </Campo>
          </div>
        </>
      ) : (
        <>
          <Aviso tipo="alerta">
            {impacto.isPending
              ? "Calculando el impacto…"
              : `La versión ${impacto.data?.version_vigente ?? ""} se cerrará. Con ella se evaluaron ${impacto.data?.inspecciones_evaluadas ?? 0} inspecciones, que conservarán su criterio original.`}
          </Aviso>
          <p>
            Nueva tolerancia: <strong>{minimo}° a {maximo}°</strong>, vigente desde ahora.
          </p>
          <MensajeError error={guardar.error} />
        </>
      )}
    </Dialogo>
  );
}

function DialogoNuevaReceta({ abierto, alCerrar, alCrear }: { abierto: boolean; alCerrar: () => void; alCrear: (id: number) => void }) {
  const clienteConsultas = useQueryClient();
  const notificar = useNotificar();
  const vacio = { nombre: "", descripcion: "", limite_min: "", limite_max: "" };
  const [datos, setDatos] = useState(vacio);
  const [errorLocal, setErrorLocal] = useState<string | null>(null);

  const crear = useMutation({
    mutationFn: () =>
      api<Receta>("/recetas/", {
        metodo: "POST",
        cuerpo: { ...datos, limite_min: aGrados(datos.limite_min), limite_max: aGrados(datos.limite_max) },
      }),
    onSuccess: (receta) => {
      notificar("Receta creada");
      void clienteConsultas.invalidateQueries({ queryKey: ["recetas"] });
      void clienteConsultas.invalidateQueries({ queryKey: ["catalogos"] });
      alCrear(receta.id);
      cerrar();
    },
  });

  function cerrar() {
    setDatos(vacio);
    setErrorLocal(null);
    crear.reset();
    alCerrar();
  }

  function guardar() {
    const error = !datos.nombre.trim() ? "Ingrese el nombre de la receta" : validarLimites(datos.limite_min, datos.limite_max);
    setErrorLocal(error);
    if (!error) crear.mutate();
  }

  const errorApi = crear.error instanceof ErrorApi ? crear.error : null;
  return (
    <Dialogo
      abierto={abierto}
      titulo="Nueva receta"
      alCerrar={cerrar}
      acciones={
        <>
          <button type="button" className="boton boton--secundario" onClick={cerrar}>Cancelar</button>
          <button type="button" className="boton boton--primario" onClick={guardar} disabled={crear.isPending}>Crear receta</button>
        </>
      }
    >
      <Campo etiqueta="Nombre" error={errorApi?.codigo === "nombre_repetido" ? errorApi.message : undefined}>
        {(p) => <input {...p} className="control" maxLength={60} value={datos.nombre} onChange={(e) => setDatos({ ...datos, nombre: e.target.value })} />}
      </Campo>
      <Campo etiqueta="Descripción" ayuda="Espesor y materialidad del alambrón">
        {(p) => <input {...p} className="control" maxLength={200} value={datos.descripcion} onChange={(e) => setDatos({ ...datos, descripcion: e.target.value })} />}
      </Campo>
      <div className="rejilla-campos">
        <Campo etiqueta="Límite mínimo (°)">
          {(p) => <input {...p} className="control" inputMode="decimal" value={datos.limite_min} onChange={(e) => setDatos({ ...datos, limite_min: e.target.value })} />}
        </Campo>
        <Campo etiqueta="Límite máximo (°)">
          {(p) => <input {...p} className="control" inputMode="decimal" value={datos.limite_max} onChange={(e) => setDatos({ ...datos, limite_max: e.target.value })} />}
        </Campo>
      </div>
      {errorLocal && <Aviso tipo="error">{errorLocal}</Aviso>}
      {errorApi && errorApi.codigo !== "nombre_repetido" && <Aviso tipo="error">{errorApi.message}</Aviso>}
    </Dialogo>
  );
}
