/** Sesión del usuario: quién está conectado, qué puede hacer, y el inicio y cierre de sesión. */
import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { api, ErrorApi, fijarTokenCsrf, registrarExpiracionSesion } from "../api/cliente";
import type { Capacidad, Sesion } from "../api/tipos";

interface ValorSesion {
  sesion: Sesion | null;
  cargando: boolean;
  expirada: boolean;
  iniciar: (username: string, password: string) => Promise<Sesion>;
  cerrar: () => Promise<void>;
  puede: (capacidad: Capacidad) => boolean;
}

const Contexto = createContext<ValorSesion | null>(null);

export function ProveedorSesion({ children }: { children: ReactNode }) {
  const clienteConsultas = useQueryClient();
  const [sesion, setSesion] = useState<Sesion | null>(null);
  const [cargando, setCargando] = useState(true);
  const [expirada, setExpirada] = useState(false);

  useEffect(() => {
    registrarExpiracionSesion(() => {
      setSesion((actual) => {
        if (actual) setExpirada(true);
        return null;
      });
      clienteConsultas.clear();
    });
    api<Sesion>("/auth/sesion/")
      .then(setSesion)
      .catch(() => setSesion(null))
      .finally(() => setCargando(false));
  }, [clienteConsultas]);

  const iniciar = useCallback(async (username: string, password: string) => {
    const nueva = await api<Sesion>("/auth/inicio-sesion/", { metodo: "POST", cuerpo: { username, password } });
    // Django rota el token CSRF al iniciar sesión: se reemplaza el que estaba en memoria.
    fijarTokenCsrf(nueva.csrf ?? null);
    setExpirada(false);
    setSesion(nueva);
    return nueva;
  }, []);

  const cerrar = useCallback(async () => {
    try {
      await api("/auth/cierre-sesion/", { metodo: "POST" });
    } catch (error) {
      if (!(error instanceof ErrorApi)) throw error;
    } finally {
      fijarTokenCsrf(null);
      clienteConsultas.clear();
      setSesion(null);
    }
  }, [clienteConsultas]);

  const valor = useMemo<ValorSesion>(
    () => ({
      sesion,
      cargando,
      expirada,
      iniciar,
      cerrar,
      puede: (capacidad) => Boolean(sesion?.capacidades.includes(capacidad)),
    }),
    [sesion, cargando, expirada, iniciar, cerrar],
  );

  return <Contexto.Provider value={valor}>{children}</Contexto.Provider>;
}

export function useSesion(): ValorSesion {
  const valor = useContext(Contexto);
  if (!valor) throw new Error("useSesion debe usarse dentro de ProveedorSesion");
  return valor;
}
