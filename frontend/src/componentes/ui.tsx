import { AlertTriangle, CheckCircle2, Info, Inbox, X, XCircle, type LucideIcon } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useId, useRef, type ReactNode } from "react";

import { ErrorApi } from "../api/cliente";

/* ---------- Avisos ---------- */

type TipoAviso = "info" | "error" | "alerta" | "exito";
const ICONOS_AVISO = { info: Info, error: XCircle, alerta: AlertTriangle, exito: CheckCircle2 };

export function Aviso({ tipo = "info", children }: { tipo?: TipoAviso; children: ReactNode }) {
  const Icono = ICONOS_AVISO[tipo];
  return (
    <div className={`aviso aviso--${tipo}`} role={tipo === "error" || tipo === "alerta" ? "alert" : "status"}>
      <Icono size={16} aria-hidden="true" />
      <div>{children}</div>
    </div>
  );
}

export function MensajeError({ error }: { error: unknown }) {
  if (!error) return null;
  const mensaje = error instanceof ErrorApi ? error.message : "No se pudo completar la operación.";
  return <Aviso tipo="error">{mensaje}</Aviso>;
}

/* ---------- Carga y vacío ---------- */

export function Esqueleto({ alto = 16, ancho = "100%" }: { alto?: number; ancho?: number | string }) {
  return <div className="esqueleto" style={{ height: alto, width: ancho }} aria-hidden="true" />;
}

export function Cargando({ filas = 4 }: { filas?: number }) {
  return (
    <div className="pila" style={{ padding: 20 }} role="status" aria-label="Cargando">
      {Array.from({ length: filas }, (_, i) => (
        <Esqueleto key={i} alto={14} ancho={`${90 - i * 12}%`} />
      ))}
    </div>
  );
}

export function Vacio({
  titulo,
  children,
  accion,
  icono: Icono = Inbox,
}: {
  titulo: string;
  children?: ReactNode;
  accion?: ReactNode;
  icono?: LucideIcon;
}) {
  return (
    <div className="vacio">
      <Icono size={22} aria-hidden="true" />
      <strong>{titulo}</strong>
      {children && <p>{children}</p>}
      {accion}
    </div>
  );
}

/* ---------- Estructura ---------- */

export function CabeceraPagina({
  titulo,
  descripcion,
  acciones,
}: {
  titulo: string;
  descripcion?: ReactNode;
  acciones?: ReactNode;
}) {
  return (
    <div className="cabecera-pagina">
      <div>
        <h1>{titulo}</h1>
        {descripcion && <p className="cabecera-pagina__descripcion">{descripcion}</p>}
      </div>
      {acciones && <div className="cabecera-pagina__acciones">{acciones}</div>}
    </div>
  );
}

export function Tarjeta({
  titulo,
  nota,
  acciones,
  children,
  sinMargen = false,
  className = "",
}: {
  titulo?: ReactNode;
  nota?: ReactNode;
  acciones?: ReactNode;
  children: ReactNode;
  sinMargen?: boolean;
  className?: string;
}) {
  return (
    <section className={`tarjeta ${className}`}>
      {(titulo || acciones) && (
        <header className="tarjeta__cabecera">
          <div>
            {titulo && <h2>{titulo}</h2>}
            {nota && <p>{nota}</p>}
          </div>
          {acciones}
        </header>
      )}
      <div className={sinMargen ? "" : "tarjeta__cuerpo"}>{children}</div>
    </section>
  );
}

/* ---------- Formularios ---------- */

interface PropsCampo {
  etiqueta: string;
  error?: string;
  ayuda?: string;
  children: (props: { id: string; "aria-invalid": boolean; "aria-describedby"?: string }) => ReactNode;
}

/** Etiqueta, control, ayuda y error enlazados para lectores de pantalla. */
export function Campo({ etiqueta, error, ayuda, children }: PropsCampo) {
  const id = useId();
  const idAyuda = `${id}-ayuda`;
  const idError = `${id}-error`;
  const descritoPor = [ayuda && idAyuda, error && idError].filter(Boolean).join(" ") || undefined;
  return (
    <div className="campo">
      <label className="campo__etiqueta" htmlFor={id}>
        {etiqueta}
      </label>
      {children({ id, "aria-invalid": Boolean(error), "aria-describedby": descritoPor })}
      {error ? (
        <span className="campo__error" id={idError}>
          {error}
        </span>
      ) : (
        ayuda && (
          <span className="campo__ayuda" id={idAyuda}>
            {ayuda}
          </span>
        )
      )}
    </div>
  );
}

export function Segmentado<T extends string>({
  opciones,
  valor,
  alCambiar,
  etiqueta,
}: {
  opciones: { valor: T; texto: string }[];
  valor: T;
  alCambiar: (valor: T) => void;
  etiqueta: string;
}) {
  return (
    <div className="segmentado" role="group" aria-label={etiqueta}>
      {opciones.map((o) => (
        <button key={o.valor} type="button" aria-pressed={o.valor === valor} onClick={() => alCambiar(o.valor)}>
          {o.texto}
        </button>
      ))}
    </div>
  );
}

/* ---------- Capas ---------- */

function useCapa(abierto: boolean, alCerrar: () => void) {
  const referencia = useRef<HTMLDivElement>(null);
  // Se guarda la función de cierre más reciente en una referencia. Si el efecto dependiera de ella,
  // cada render del formulario (cada tecla) lo volvería a ejecutar y el foco saltaría al primer campo.
  const cerrar = useRef(alCerrar);
  useEffect(() => {
    cerrar.current = alCerrar;
  });
  // El foco se mueve solo al abrir: al primer campo, y al cerrar vuelve a donde estaba.
  useEffect(() => {
    if (!abierto) return;
    const anterior = document.activeElement as HTMLElement | null;
    const teclado = (e: KeyboardEvent) => e.key === "Escape" && cerrar.current();
    document.addEventListener("keydown", teclado);
    const cuadro = requestAnimationFrame(() => {
      const primero = referencia.current?.querySelector<HTMLElement>(
        "input, select, textarea, button:not([data-cerrar])",
      );
      (primero ?? referencia.current)?.focus();
    });
    return () => {
      cancelAnimationFrame(cuadro);
      document.removeEventListener("keydown", teclado);
      anterior?.focus?.();
    };
  }, [abierto]);
  return referencia;
}

interface PropsDialogo {
  abierto: boolean;
  titulo: string;
  descripcion?: ReactNode;
  alCerrar: () => void;
  children: ReactNode;
  acciones: ReactNode;
}

export function Dialogo({ abierto, titulo, descripcion, alCerrar, children, acciones }: PropsDialogo) {
  const referencia = useCapa(abierto, alCerrar);
  const idTitulo = useId();
  return (
    <AnimatePresence>
      {abierto && (
        <>
          <motion.div
            className="velo"
            onClick={alCerrar}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.15 }}
          />
          <motion.div
            ref={referencia}
            className="dialogo"
            role="dialog"
            aria-modal="true"
            aria-labelledby={idTitulo}
            tabIndex={-1}
            initial={{ opacity: 0, y: 8, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 4, scale: 0.98 }}
            transition={{ duration: 0.18, ease: [0.2, 0.8, 0.2, 1] }}
          >
            <div className="dialogo__cabecera">
              <h2 id={idTitulo}>{titulo}</h2>
              {descripcion && <p>{descripcion}</p>}
            </div>
            <div className="dialogo__cuerpo">{children}</div>
            <div className="dialogo__acciones">{acciones}</div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}

/** Panel que entra desde la derecha: detalle sin perder el contexto de la lista. */
export function Cajon({
  abierto,
  titulo,
  subtitulo,
  alCerrar,
  children,
  pie,
}: {
  abierto: boolean;
  titulo: ReactNode;
  subtitulo?: ReactNode;
  alCerrar: () => void;
  children: ReactNode;
  pie?: ReactNode;
}) {
  const referencia = useCapa(abierto, alCerrar);
  const idTitulo = useId();
  return (
    <AnimatePresence>
      {abierto && (
        <>
          <motion.div
            className="velo"
            onClick={alCerrar}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.15 }}
          />
          <motion.aside
            ref={referencia}
            className="cajon"
            role="dialog"
            aria-modal="true"
            aria-labelledby={idTitulo}
            tabIndex={-1}
            initial={{ x: 40, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
            exit={{ x: 40, opacity: 0 }}
            transition={{ duration: 0.22, ease: [0.2, 0.8, 0.2, 1] }}
          >
            <header className="cajon__cabecera">
              <div>
                <h2 id={idTitulo}>{titulo}</h2>
                {subtitulo && <p>{subtitulo}</p>}
              </div>
              <button type="button" className="boton boton--fantasma boton--icono" onClick={alCerrar} aria-label="Cerrar" data-cerrar>
                <X size={18} />
              </button>
            </header>
            <div className="cajon__cuerpo">{children}</div>
            {pie && <footer className="cajon__pie">{pie}</footer>}
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}

export function Paginacion({
  pagina,
  paginas,
  total,
  alCambiar,
}: {
  pagina: number;
  paginas: number;
  total: number;
  alCambiar: (pagina: number) => void;
}) {
  return (
    <div className="paginacion">
      <span>
        {total.toLocaleString("es-CL")} {total === 1 ? "registro" : "registros"}
      </span>
      <div className="paginacion__botones">
        <span style={{ alignSelf: "center", marginRight: 8 }}>
          {pagina} de {Math.max(paginas, 1)}
        </span>
        <button type="button" className="boton boton--secundario boton--chico" disabled={pagina <= 1} onClick={() => alCambiar(pagina - 1)}>
          Anterior
        </button>
        <button type="button" className="boton boton--secundario boton--chico" disabled={pagina >= paginas} onClick={() => alCambiar(pagina + 1)}>
          Siguiente
        </button>
      </div>
    </div>
  );
}
