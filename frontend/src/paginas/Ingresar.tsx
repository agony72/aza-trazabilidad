import { LogIn } from "lucide-react";
import { motion } from "motion/react";
import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router";

import { ErrorApi } from "../api/cliente";
import { INICIO_POR_ROL } from "../app/navegacion";
import { Logotipo } from "../componentes/Logotipo";
import { Aviso, Campo } from "../componentes/ui";
import { useSesion } from "../sesion/SesionContexto";
import "./Ingresar.css";

/** Inicio de sesión. Los mensajes de error son los que entrega la API, sin reinterpretarlos. */
export function Ingresar() {
  const { sesion, iniciar, expirada } = useSesion();
  const navegar = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  if (sesion) return <Navigate to={INICIO_POR_ROL[sesion.rol.codigo]} replace />;

  async function enviar(evento: FormEvent) {
    evento.preventDefault();
    setError(null);
    if (!username.trim() || !password) {
      setError("Ingrese su nombre de usuario y su clave.");
      return;
    }
    setEnviando(true);
    try {
      const nueva = await iniciar(username.trim().toLowerCase(), password);
      // Destino fijo según el perfil: nunca una URL recibida por parámetro (redirección abierta).
      void navegar(INICIO_POR_ROL[nueva.rol.codigo], { replace: true });
    } catch (excepcion) {
      setPassword("");
      setError(excepcion instanceof ErrorApi ? excepcion.message : "No se pudo iniciar sesión.");
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="ingreso">
      <motion.main
        className="ingreso__tarjeta"
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3, ease: [0.2, 0.8, 0.2, 1] }}
      >
        <div className="ingreso__marca">
          <Logotipo tamano={36} />
          <div>
            <h1>AZA Trazabilidad</h1>
            <p>Monitoreo de la salida de alambrón</p>
          </div>
        </div>

        {expirada && <Aviso tipo="info">Su sesión terminó por inactividad o por tiempo. Vuelva a ingresar.</Aviso>}

        <form onSubmit={enviar} noValidate className="ingreso__formulario">
          <Campo etiqueta="Nombre de usuario">
            {(props) => (
              <input
                {...props}
                className="control"
                autoComplete="username"
                autoCapitalize="none"
                spellCheck={false}
                maxLength={50}
                value={username}
                onChange={(e) => setUsername(e.target.value)}
              />
            )}
          </Campo>
          <Campo etiqueta="Clave">
            {(props) => (
              <input
                {...props}
                className="control"
                type="password"
                autoComplete="current-password"
                maxLength={128}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            )}
          </Campo>
          {error && <Aviso tipo="error">{error}</Aviso>}
          <button type="submit" className="boton boton--primario ingreso__boton" disabled={enviando}>
            <LogIn size={16} aria-hidden="true" />
            {enviando ? "Ingresando…" : "Ingresar"}
          </button>
        </form>
        <p className="ingreso__pie">
          Tras cinco intentos fallidos la cuenta se bloquea durante quince minutos. Si olvidó su clave, pídale al
          administrador del sistema que la restablezca.
        </p>
      </motion.main>
    </div>
  );
}
