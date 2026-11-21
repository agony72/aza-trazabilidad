import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, KeyRound, Plus, ShieldOff } from "lucide-react";
import { useState } from "react";

import { api, ErrorApi } from "../../api/cliente";
import type { EquipoCaptura, Pagina } from "../../api/tipos";
import { useNotificar } from "../../componentes/Notificaciones";
import { Aviso, CabeceraPagina, Campo, Cargando, Dialogo, MensajeError, Vacio } from "../../componentes/ui";
import { hace } from "../../utilidades/formato";

/**
 * Credenciales de servicio del sistema de captura. La clave se ve
 * una sola vez al emitirla; después solo queda su prefijo para identificarla.
 */
export function Equipos() {
  const notificar = useNotificar();
  const clienteConsultas = useQueryClient();
  const [creando, setCreando] = useState(false);
  const [nombre, setNombre] = useState("");
  const [claveEmitida, setClaveEmitida] = useState<{ equipo: string; clave: string } | null>(null);
  const [revocando, setRevocando] = useState<EquipoCaptura | null>(null);
  const [rotando, setRotando] = useState<EquipoCaptura | null>(null);

  const equipos = useQuery({ queryKey: ["equipos"], queryFn: () => api<Pagina<EquipoCaptura>>("/equipos/") });
  const refrescar = () => void clienteConsultas.invalidateQueries({ queryKey: ["equipos"] });

  const crear = useMutation({
    mutationFn: () => api<EquipoCaptura>("/equipos/", { metodo: "POST", cuerpo: { nombre: nombre.trim() } }),
    onSuccess: () => {
      notificar("Equipo registrado. Emita su credencial para conectarlo.");
      setNombre("");
      setCreando(false);
      refrescar();
    },
  });
  const emitir = useMutation({
    mutationFn: (equipo: EquipoCaptura) => api<EquipoCaptura>(`/equipos/${equipo.id}/emitir-clave/`, { metodo: "POST" }),
    // La clave completa solo viene en esta respuesta, por eso se guarda en el estado para mostrarla una vez.
    onSuccess: (respuesta) => {
      setRotando(null);
      setClaveEmitida({ equipo: respuesta.nombre, clave: respuesta.clave ?? "" });
      refrescar();
    },
  });
  // Revocar no borra el equipo: deja de aceptar su clave y su historial queda intacto.
  const revocar = useMutation({
    mutationFn: (equipo: EquipoCaptura) => api(`/equipos/${equipo.id}/revocar/`, { metodo: "POST" }),
    onSuccess: () => {
      notificar("Credencial revocada");
      setRevocando(null);
      refrescar();
    },
  });

  async function copiar() {
    if (!claveEmitida) return;
    // Sin HTTPS el navegador no deja usar el portapapeles; en ese caso se copia a mano.
    try {
      await navigator.clipboard.writeText(claveEmitida.clave);
      notificar("Clave copiada al portapapeles");
    } catch {
      notificar("No se pudo copiar. Seleccione la clave y cópiela a mano.", "error");
    }
  }

  // Rotar corta la conexión de la planta hasta que el agente tenga la clave nueva, por eso se confirma.
  function pedirClave(equipo: EquipoCaptura) {
    if (equipo.tiene_clave) setRotando(equipo);
    else emitir.mutate(equipo);
  }

  function cerrarRotacion() {
    setRotando(null);
    emitir.reset();
  }

  return (
    <div className="pagina">
      <CabeceraPagina
        titulo="Equipos de captura"
        descripcion="Cada equipo de planta envía resultados con su propia credencial, separada de las cuentas de las personas y revocable en cualquier momento."
        acciones={
          <button type="button" className="boton boton--primario" onClick={() => setCreando(true)}>
            <Plus size={16} aria-hidden="true" />
            Registrar equipo
          </button>
        }
      />
      <MensajeError error={equipos.error ?? (rotando ? null : emitir.error)} />
      <section className="tarjeta">
        {equipos.isPending ? (
          <Cargando />
        ) : !equipos.data?.resultados.length ? (
          <Vacio titulo="No hay equipos registrados" />
        ) : (
          <div className="tabla-contenedor">
            <table className="tabla">
              <thead>
                <tr>
                  <th>Equipo</th>
                  <th>Credencial</th>
                  <th>Último contacto</th>
                  <th className="num">Cola local</th>
                  <th>Acciones</th>
                </tr>
              </thead>
              <tbody>
                {equipos.data.resultados.map((e) => (
                  <tr key={e.id}>
                    <td>
                      <strong>{e.nombre}</strong>
                      <div className="tenue">{e.version_agente ? `Agente ${e.version_agente}` : e.descripcion}</div>
                    </td>
                    <td>{e.tiene_clave ? <>Activa, prefijo <code>{e.prefijo_clave}</code></> : e.revocado_en ? "Revocada" : "Sin emitir"}</td>
                    <td className="tenue">{hace(e.ultimo_contacto)}</td>
                    <td className="num">
                      {e.pendientes_envio}
                      {e.capacidad_cola ? ` / ${e.capacidad_cola}` : ""}
                    </td>
                    <td>
                      <div className="fila" style={{ gap: 4 }}>
                        <button type="button" className="boton boton--fantasma boton--chico" disabled={emitir.isPending} onClick={() => pedirClave(e)}>
                          <KeyRound size={14} aria-hidden="true" />
                          {e.tiene_clave ? "Rotar clave" : "Emitir clave"}
                        </button>
                        {e.tiene_clave && (
                          <button type="button" className="boton boton--fantasma boton--chico" onClick={() => setRevocando(e)}>
                            <ShieldOff size={14} aria-hidden="true" />
                            Revocar
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <Dialogo
        abierto={creando}
        titulo="Registrar equipo de captura"
        alCerrar={() => setCreando(false)}
        acciones={
          <>
            <button type="button" className="boton boton--secundario" onClick={() => setCreando(false)}>Cancelar</button>
            <button type="button" className="boton boton--primario" disabled={!nombre.trim() || crear.isPending} onClick={() => crear.mutate()}>
              Registrar equipo
            </button>
          </>
        }
      >
        <Campo etiqueta="Nombre del equipo" error={crear.error instanceof ErrorApi ? (crear.error.campo("nombre") ?? crear.error.message) : undefined}>
          {(p) => <input {...p} className="control" maxLength={60} value={nombre} onChange={(e) => setNombre(e.target.value)} />}
        </Campo>
      </Dialogo>

      <Dialogo
        abierto={rotando !== null}
        titulo={`Rotar la clave de ${rotando?.nombre ?? ""}`}
        alCerrar={cerrarRotacion}
        acciones={
          <>
            <button type="button" className="boton boton--secundario" onClick={cerrarRotacion}>Cancelar</button>
            <button type="button" className="boton boton--primario" disabled={emitir.isPending} onClick={() => rotando && emitir.mutate(rotando)}>
              Rotar clave
            </button>
          </>
        }
      >
        <MensajeError error={emitir.error} />
        <p>La clave actual deja de funcionar en este momento. El equipo guardará sus resultados en la cola local hasta que se configure la clave nueva en el agente.</p>
      </Dialogo>

      {/* La clave no se vuelve a mostrar: este diálogo solo se cierra con el botón, no con Escape ni con un clic fuera. */}
      <Dialogo
        abierto={claveEmitida !== null}
        titulo={`Credencial de ${claveEmitida?.equipo ?? ""}`}
        alCerrar={() => undefined}
        acciones={
          <>
            <button type="button" className="boton boton--secundario" onClick={() => void copiar()}>
              <Copy size={16} aria-hidden="true" />
              Copiar
            </button>
            <button type="button" className="boton boton--primario" onClick={() => setClaveEmitida(null)}>
              Ya la guardé
            </button>
          </>
        }
      >
        <Aviso tipo="alerta">Copie la clave ahora: no se volverá a mostrar. La clave anterior de este equipo dejó de funcionar.</Aviso>
        <code className="codigo-clave">{claveEmitida?.clave}</code>
        <p className="texto-tenue">Configúrela en el agente de planta como AZA_CLAVE_SERVICIO.</p>
      </Dialogo>

      <Dialogo
        abierto={revocando !== null}
        titulo={`Revocar la credencial de ${revocando?.nombre ?? ""}`}
        alCerrar={() => setRevocando(null)}
        acciones={
          <>
            <button type="button" className="boton boton--secundario" onClick={() => setRevocando(null)}>Cancelar</button>
            <button type="button" className="boton boton--peligro" disabled={revocar.isPending} onClick={() => revocando && revocar.mutate(revocando)}>
              Revocar credencial
            </button>
          </>
        }
      >
        <MensajeError error={revocar.error} />
        <p>El equipo dejará de poder enviar resultados de inmediato. Sus resultados se acumularán en la cola local hasta que tenga una clave nueva.</p>
      </Dialogo>
    </div>
  );
}
