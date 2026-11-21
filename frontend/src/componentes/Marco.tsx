import { useQuery } from "@tanstack/react-query";
import { LogOut, Menu, Moon, Sun, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router";

import { api } from "../api/cliente";
import type { EstadoEquipo } from "../api/tipos";
import { MENU, tituloDeRuta } from "../app/navegacion";
import { useTema } from "../app/tema";
import { useSesion } from "../sesion/SesionContexto";
import { Logotipo } from "./Logotipo";
import "./Marco.css";

// Texto opcional al pie del menú, por ejemplo para distinguir un servidor de pruebas del de planta.
const AVISO_ENTORNO = import.meta.env.VITE_AVISO_ENTORNO?.trim();

const GRUPOS = ["Operación", "Análisis", "Configuración"] as const;

export function Marco() {
  const { sesion, puede } = useSesion();
  const ubicacion = useLocation();
  const [menuAbierto, setMenuAbierto] = useState(false);

  useEffect(() => {
    setMenuAbierto(false);
    window.scrollTo(0, 0);
  }, [ubicacion.pathname]);
  if (!sesion) return null;

  const visibles = MENU.filter((e) => puede(e.capacidad));
  // El operador solo tiene su pantalla de planta: no necesita menú lateral.
  const conLateral = visibles.length > 1;

  return (
    <div className={`marco${conLateral ? "" : " marco--sin-lateral"}`} data-menu-abierto={menuAbierto}>
      <a className="saltar-contenido" href="#contenido">
        Saltar al contenido
      </a>

      {conLateral && (
        <aside className="lateral" aria-label="Navegación principal">
          <div className="lateral__marca">
            <Logotipo />
            <span>AZA Trazabilidad</span>
            <button
              type="button"
              className="boton boton--fantasma boton--icono lateral__cerrar"
              onClick={() => setMenuAbierto(false)}
              aria-label="Cerrar menú"
            >
              <X size={18} />
            </button>
          </div>
          <nav>
            {GRUPOS.map((grupo) => {
              const entradas = visibles.filter((e) => e.grupo === grupo);
              if (!entradas.length) return null;
              return (
                <div className="lateral__grupo" key={grupo}>
                  <p className="lateral__titulo">{grupo}</p>
                  <ul>
                    {entradas.map(({ ruta, etiqueta, icono: Icono }) => (
                      <li key={ruta}>
                        <NavLink to={ruta} className="lateral__enlace">
                          {({ isActive }) => (
                            <>
                              {isActive && (
                                <motion.span
                                  layoutId="lateral-activo"
                                  className="lateral__activo"
                                  transition={{ type: "spring", stiffness: 500, damping: 40 }}
                                />
                              )}
                              <Icono size={16} aria-hidden="true" />
                              <span>{etiqueta}</span>
                            </>
                          )}
                        </NavLink>
                      </li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </nav>
          {AVISO_ENTORNO && <p className="lateral__pie">{AVISO_ENTORNO}</p>}
        </aside>
      )}
      {conLateral && <div className="marco__velo" onClick={() => setMenuAbierto(false)} aria-hidden="true" />}

      <div className="marco__principal">
        <header className="superior">
          {conLateral ? (
            <button
              type="button"
              className="boton boton--fantasma boton--icono superior__menu"
              onClick={() => setMenuAbierto(true)}
              aria-label="Abrir menú"
            >
              <Menu size={18} />
            </button>
          ) : (
            <div className="superior__marca">
              <Logotipo />
              <span>AZA Trazabilidad</span>
            </div>
          )}
          <p className="superior__titulo">{tituloDeRuta(ubicacion.pathname)}</p>
          <div className="superior__derecha">
            {puede("estado_captura") && <EstadoCaptura />}
            <BotonTema />
            <MenuUsuario />
          </div>
        </header>
        <main id="contenido" className="contenido" tabIndex={-1}>
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={ubicacion.pathname}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.16, ease: [0.2, 0.8, 0.2, 1] }}
            >
              <Outlet />
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  );
}

/** Estado del enlace con la planta, siempre a la vista (equivale a la barra inferior de APP-AZA). */
function EstadoCaptura() {
  const consulta = useQuery({
    queryKey: ["estado-captura"],
    queryFn: () => api<EstadoEquipo[]>("/monitoreo/equipos/", { automatica: true }),
    refetchInterval: 15_000,
  });
  const equipos = consulta.data ?? [];
  const sinContacto = equipos.some((e) => e.sin_contacto);
  const pendientes = equipos.reduce((suma, e) => suma + e.pendientes_envio, 0);
  const estado = consulta.isError ? "mal" : sinContacto ? "aviso" : "ok";
  const texto = consulta.isError
    ? "Sin conexión"
    : !equipos.length
      ? "Sin equipos"
      : sinContacto
        ? "Captura sin contacto"
        : "Captura en línea";

  return (
    <div className="superior__estado" title={`${pendientes} resultados pendientes en la cola de planta`}>
      <span className={`punto punto--${estado}`} />
      <span>{texto}</span>
      {pendientes > 0 && <span className="superior__cola">{pendientes} en cola</span>}
    </div>
  );
}

function BotonTema() {
  const { tema, alternar } = useTema();
  return (
    <button
      type="button"
      className="boton boton--fantasma boton--icono"
      onClick={alternar}
      aria-label={tema === "oscuro" ? "Usar tema claro" : "Usar tema oscuro"}
      title={tema === "oscuro" ? "Tema claro" : "Tema oscuro"}
    >
      {tema === "oscuro" ? <Sun size={16} /> : <Moon size={16} />}
    </button>
  );
}

function MenuUsuario() {
  const { sesion, cerrar } = useSesion();
  const [abierto, setAbierto] = useState(false);
  const contenedor = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!abierto) return;
    const fuera = (e: MouseEvent) => !contenedor.current?.contains(e.target as Node) && setAbierto(false);
    const escape = (e: KeyboardEvent) => e.key === "Escape" && setAbierto(false);
    document.addEventListener("mousedown", fuera);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("mousedown", fuera);
      document.removeEventListener("keydown", escape);
    };
  }, [abierto]);

  if (!sesion) return null;
  const iniciales = sesion.nombre
    .split(" ")
    .slice(0, 2)
    .map((p) => p[0])
    .join("")
    .toUpperCase();

  return (
    <div className="desplegable" ref={contenedor}>
      <button
        type="button"
        className="superior__usuario"
        onClick={() => setAbierto((a) => !a)}
        aria-expanded={abierto}
        aria-haspopup="menu"
      >
        <span className="superior__avatar" aria-hidden="true">
          {iniciales}
        </span>
        <span className="superior__nombre">{sesion.nombre}</span>
      </button>
      <AnimatePresence>
        {abierto && (
          <motion.div
            className="menu-desplegable"
            role="menu"
            initial={{ opacity: 0, y: -4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }}
            transition={{ duration: 0.12 }}
          >
            <div className="menu-desplegable__cabecera">
              <strong>{sesion.nombre}</strong>
              <span>
                {sesion.rol.nombre}, usuario {sesion.username}
              </span>
            </div>
            <button type="button" role="menuitem" onClick={() => void cerrar()}>
              <LogOut size={15} aria-hidden="true" />
              Cerrar sesión
            </button>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
