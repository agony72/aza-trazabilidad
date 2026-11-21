import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Plus, UserCheck, UserX } from "lucide-react";
import { useState } from "react";

import { api, ErrorApi } from "../../api/cliente";
import type { CodigoRol, Pagina, Rol, Usuario } from "../../api/tipos";
import { useNotificar } from "../../componentes/Notificaciones";
import { Aviso, CabeceraPagina, Campo, Cargando, Dialogo, MensajeError, Paginacion, Vacio } from "../../componentes/ui";
import { useSesion } from "../../sesion/SesionContexto";
import { faltasClave } from "../../utilidades/clave";
import { hace } from "../../utilidades/formato";
import { useValorDiferido } from "../../utilidades/useValorDiferido";

const REGLAS_CLAVE = "Al menos 12 caracteres, con mayúsculas, minúsculas, un número y un carácter especial.";

/** Los usuarios no se borran: se desactivan y conservan su trazabilidad. */
export function Usuarios() {
  const { sesion } = useSesion();
  const notificar = useNotificar();
  const clienteConsultas = useQueryClient();
  const [pagina, setPagina] = useState(1);
  const [buscar, setBuscar] = useState("");
  const buscarDiferido = useValorDiferido(buscar);
  const [editando, setEditando] = useState<Usuario | "nuevo" | null>(null);
  const [claveDe, setClaveDe] = useState<Usuario | null>(null);
  // Desactivar deja a la persona sin acceso, así que se confirma antes, igual que con recetas y equipos.
  const [desactivando, setDesactivando] = useState<Usuario | null>(null);

  const usuarios = useQuery({
    queryKey: ["usuarios", pagina, buscarDiferido],
    queryFn: () => api<Pagina<Usuario>>("/usuarios/", { parametros: { pagina, buscar: buscarDiferido.trim() } }),
    placeholderData: keepPreviousData,
  });
  // Los perfiles salen del backend para que el selector no quede desfasado si se agrega uno.
  const roles = useQuery({ queryKey: ["roles"], queryFn: () => api<Rol[]>("/roles/") });

  const cambiarEstado = useMutation({
    mutationFn: async ({ usuario, activo }: { usuario: Usuario; activo: boolean }) => {
      await api(`/usuarios/${usuario.id}/${activo ? "reactivar" : "desactivar"}/`, { metodo: "POST" });
      return activo;
    },
    onSuccess: (activo) => {
      notificar(activo ? "Usuario reactivado" : "Usuario desactivado");
      setDesactivando(null);
      void clienteConsultas.invalidateQueries({ queryKey: ["usuarios"] });
    },
    onError: (error) => notificar(error instanceof ErrorApi ? error.message : "No se pudo cambiar el estado", "error"),
  });

  return (
    <div className="pagina">
      <CabeceraPagina
        titulo="Usuarios y roles"
        descripcion="El operador ve la planta; el supervisor consulta toda la información; el administrador además configura. Los usuarios no se borran: se desactivan."
        acciones={
          <button type="button" className="boton boton--primario" onClick={() => setEditando("nuevo")}>
            <Plus size={16} aria-hidden="true" />
            Nuevo usuario
          </button>
        }
      />
      <section className="tarjeta">
        <div className="filtros">
          <Campo etiqueta="Buscar">
            {(p) => (
              <input
                {...p}
                className="control"
                type="search"
                placeholder="Nombre o usuario"
                maxLength={50}
                value={buscar}
                onChange={(e) => {
                  setBuscar(e.target.value);
                  setPagina(1);
                }}
              />
            )}
          </Campo>
        </div>
        <MensajeError error={usuarios.error} />
        {usuarios.isPending ? (
          <Cargando />
        ) : !usuarios.data?.resultados.length ? (
          <Vacio titulo="No hay usuarios que coincidan con la búsqueda" />
        ) : (
          <>
            <div className="tabla-contenedor" style={{ borderTop: "1px solid var(--borde)" }}>
              <table className="tabla">
                <thead>
                  <tr>
                    <th>Nombre</th>
                    <th>Usuario</th>
                    <th>Rol</th>
                    <th>Último acceso</th>
                    <th>Estado</th>
                    <th>Acciones</th>
                  </tr>
                </thead>
                <tbody>
                  {usuarios.data.resultados.map((u) => {
                    const propio = u.id === sesion?.id;
                    return (
                      <tr key={u.id}>
                        <td>{u.nombre}</td>
                        <td className="tenue">{u.username}</td>
                        <td>{u.rol.nombre}</td>
                        <td className="tenue">{u.ultimo_acceso ? hace(u.ultimo_acceso) : "Nunca"}</td>
                        <td>{u.activo ? "Activo" : "Desactivado"}</td>
                        <td>
                          <div className="fila" style={{ gap: 4 }}>
                            <button type="button" className="boton boton--fantasma boton--chico" onClick={() => setEditando(u)}>
                              Editar
                            </button>
                            <button type="button" className="boton boton--fantasma boton--chico" onClick={() => setClaveDe(u)}>
                              <KeyRound size={14} aria-hidden="true" />
                              Clave
                            </button>
                            {!propio &&
                              (u.activo ? (
                                <button type="button" className="boton boton--fantasma boton--chico"
                                  onClick={() => setDesactivando(u)}>
                                  <UserX size={14} aria-hidden="true" />
                                  Desactivar
                                </button>
                              ) : (
                                <button type="button" className="boton boton--fantasma boton--chico"
                                  onClick={() => cambiarEstado.mutate({ usuario: u, activo: true })}>
                                  <UserCheck size={14} aria-hidden="true" />
                                  Reactivar
                                </button>
                              ))}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <Paginacion pagina={usuarios.data.pagina} paginas={usuarios.data.paginas} total={usuarios.data.total} alCambiar={setPagina} />
          </>
        )}
      </section>
      <DialogoUsuario objetivo={editando} roles={roles.data ?? []} alCerrar={() => setEditando(null)} />
      <DialogoClave usuario={claveDe} alCerrar={() => setClaveDe(null)} />
      <Dialogo
        abierto={desactivando !== null}
        titulo={`Desactivar a ${desactivando?.nombre ?? ""}`}
        alCerrar={() => setDesactivando(null)}
        acciones={
          <>
            <button type="button" className="boton boton--secundario" onClick={() => setDesactivando(null)}>
              Cancelar
            </button>
            <button
              type="button"
              className="boton boton--peligro"
              disabled={cambiarEstado.isPending}
              onClick={() => desactivando && cambiarEstado.mutate({ usuario: desactivando, activo: false })}
            >
              Desactivar usuario
            </button>
          </>
        }
      >
        <p>
          No podrá volver a entrar hasta que se reactive. Su cuenta no se elimina: sus registros y su historial en la
          bitácora se conservan.
        </p>
      </Dialogo>
    </div>
  );
}

function DialogoUsuario({ objetivo, roles, alCerrar }: { objetivo: Usuario | "nuevo" | null; roles: Rol[]; alCerrar: () => void }) {
  const nuevo = objetivo === "nuevo";
  const existente = objetivo && objetivo !== "nuevo" ? objetivo : null;
  const clienteConsultas = useQueryClient();
  const notificar = useNotificar();
  const [datos, setDatos] = useState({ username: "", nombre: "", rol: "OPERADOR" as CodigoRol, password: "", password_confirmacion: "" });
  const [cargado, setCargado] = useState<Usuario | "nuevo" | null>(null);
  if (objetivo !== cargado) {
    setCargado(objetivo);
    setDatos({
      username: existente?.username ?? "",
      nombre: existente?.nombre ?? "",
      rol: existente?.rol.codigo ?? "OPERADOR",
      password: "",
      password_confirmacion: "",
    });
  }

  const guardar = useMutation({
    mutationFn: () =>
      nuevo
        ? api("/usuarios/", { metodo: "POST", cuerpo: datos })
        : api(`/usuarios/${existente?.id}/`, { metodo: "PATCH", cuerpo: { nombre: datos.nombre, rol: datos.rol } }),
    onSuccess: () => {
      notificar(nuevo ? "Usuario creado" : "Usuario actualizado");
      void clienteConsultas.invalidateQueries({ queryKey: ["usuarios"] });
      guardar.reset();
      alCerrar();
    },
  });
  const error = guardar.error instanceof ErrorApi ? guardar.error : null;
  const faltas = nuevo && datos.password ? faltasClave(datos.password) : [];

  return (
    <Dialogo
      abierto={objetivo !== null}
      titulo={nuevo ? "Nuevo usuario" : `Editar ${existente?.username ?? ""}`}
      alCerrar={() => {
        guardar.reset();
        alCerrar();
      }}
      acciones={
        <>
          <button type="button" className="boton boton--secundario" onClick={alCerrar}>Cancelar</button>
          <button type="button" className="boton boton--primario" onClick={() => guardar.mutate()}
            disabled={guardar.isPending || (nuevo && (faltas.length > 0 || !datos.password))}>
            {nuevo ? "Crear usuario" : "Guardar cambios"}
          </button>
        </>
      }
    >
      {nuevo && (
        <Campo etiqueta="Nombre de usuario" error={error?.campo("username")} ayuda="Minúsculas, números, punto o guion. Ej.: jperez">
          {(p) => <input {...p} className="control" autoComplete="off" maxLength={50} value={datos.username}
            onChange={(e) => setDatos({ ...datos, username: e.target.value.toLowerCase() })} />}
        </Campo>
      )}
      <Campo etiqueta="Nombre completo" error={error?.campo("nombre")}>
        {(p) => <input {...p} className="control" maxLength={120} value={datos.nombre} onChange={(e) => setDatos({ ...datos, nombre: e.target.value })} />}
      </Campo>
      <Campo etiqueta="Rol" error={error?.campo("rol")}>
        {(p) => (
          <select {...p} className="control" value={datos.rol} onChange={(e) => setDatos({ ...datos, rol: e.target.value as CodigoRol })}>
            {roles.map((r) => <option key={r.codigo} value={r.codigo}>{r.nombre}</option>)}
          </select>
        )}
      </Campo>
      {nuevo && (
        <>
          <Campo etiqueta="Clave inicial" ayuda={REGLAS_CLAVE} error={faltas[0] ?? error?.campo("password")}>
            {(p) => <input {...p} type="password" autoComplete="new-password" className="control" maxLength={128} value={datos.password}
              onChange={(e) => setDatos({ ...datos, password: e.target.value })} />}
          </Campo>
          <Campo etiqueta="Repita la clave" error={error?.campo("password_confirmacion")}>
            {(p) => <input {...p} type="password" autoComplete="new-password" className="control" maxLength={128} value={datos.password_confirmacion}
              onChange={(e) => setDatos({ ...datos, password_confirmacion: e.target.value })} />}
          </Campo>
        </>
      )}
      {error && !Object.keys(error.errores).length && <Aviso tipo="error">{error.message}</Aviso>}
    </Dialogo>
  );
}

function DialogoClave({ usuario, alCerrar }: { usuario: Usuario | null; alCerrar: () => void }) {
  const notificar = useNotificar();
  const [clave, setClave] = useState("");
  const [repetida, setRepetida] = useState("");
  const guardar = useMutation({
    mutationFn: () => api(`/usuarios/${usuario?.id}/establecer-clave/`, { metodo: "POST", cuerpo: { password: clave, password_confirmacion: repetida } }),
    onSuccess: () => {
      notificar("Clave actualizada");
      cerrar();
    },
  });
  function cerrar() {
    setClave("");
    setRepetida("");
    guardar.reset();
    alCerrar();
  }
  const faltas = clave ? faltasClave(clave) : [];
  const error = guardar.error instanceof ErrorApi ? guardar.error : null;
  return (
    <Dialogo
      abierto={usuario !== null}
      titulo={`Restablecer la clave de ${usuario?.username ?? ""}`}
      alCerrar={cerrar}
      acciones={
        <>
          <button type="button" className="boton boton--secundario" onClick={cerrar}>Cancelar</button>
          <button type="button" className="boton boton--primario" disabled={!clave || faltas.length > 0 || guardar.isPending}
            onClick={() => guardar.mutate()}>Guardar clave</button>
        </>
      }
    >
      <Campo etiqueta="Clave nueva" ayuda={REGLAS_CLAVE} error={faltas[0] ?? error?.campo("password")}>
        {(p) => <input {...p} type="password" autoComplete="new-password" className="control" value={clave} onChange={(e) => setClave(e.target.value)} />}
      </Campo>
      <Campo etiqueta="Repita la clave" error={error?.campo("password_confirmacion")}>
        {(p) => <input {...p} type="password" autoComplete="new-password" className="control" value={repetida} onChange={(e) => setRepetida(e.target.value)} />}
      </Campo>
    </Dialogo>
  );
}
