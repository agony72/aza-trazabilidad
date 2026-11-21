/** Avisos breves en la esquina de la pantalla (por ejemplo, "Usuario creado"). */
import { CheckCircle2, XCircle } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { createContext, useCallback, useContext, useState, type ReactNode } from "react";

interface Notificacion {
  id: number;
  texto: string;
  tipo: "exito" | "error";
}

const Contexto = createContext<(texto: string, tipo?: Notificacion["tipo"]) => void>(() => undefined);

// Identificador correlativo: no necesita ser aleatorio, solo distinto entre avisos.
let siguienteId = 0;

export function ProveedorNotificaciones({ children }: { children: ReactNode }) {
  const [lista, setLista] = useState<Notificacion[]>([]);

  const notificar = useCallback((texto: string, tipo: Notificacion["tipo"] = "exito") => {
    const id = ++siguienteId;
    setLista((actual) => [...actual.slice(-2), { id, texto, tipo }]);
    window.setTimeout(() => setLista((actual) => actual.filter((n) => n.id !== id)), 4000);
  }, []);

  return (
    <Contexto.Provider value={notificar}>
      {children}
      <div className="notificaciones" role="status" aria-live="polite">
        <AnimatePresence initial={false}>
          {lista.map((n) => (
            <motion.div
              key={n.id}
              layout
              className={`notificacion notificacion--${n.tipo}`}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, x: 24 }}
              transition={{ duration: 0.2 }}
            >
              {n.tipo === "exito" ? <CheckCircle2 size={16} aria-hidden="true" /> : <XCircle size={16} aria-hidden="true" />}
              {n.texto}
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </Contexto.Provider>
  );
}

export const useNotificar = () => useContext(Contexto);
