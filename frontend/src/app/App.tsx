import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ShieldAlert } from "lucide-react";
import { lazy, Suspense, type ReactNode } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from "react-router";

import { ErrorApi } from "../api/cliente";
import type { Capacidad } from "../api/tipos";
import { Marco } from "../componentes/Marco";
import { ProveedorNotificaciones } from "../componentes/Notificaciones";
import { Cargando, Vacio } from "../componentes/ui";
import { Ingresar } from "../paginas/Ingresar";
import { Planta } from "../paginas/Planta";
import { ProveedorSesion, useSesion } from "../sesion/SesionContexto";
import { INICIO_POR_ROL } from "./navegacion";

// Cada pantalla se descarga solo cuando se visita: el operador no carga la administración.
const Auditoria = lazy(() => import("../paginas/Auditoria").then((m) => ({ default: m.Auditoria })));
const DetalleInspeccion = lazy(() => import("../paginas/DetalleInspeccion").then((m) => ({ default: m.DetalleInspeccion })));
const Expediente = lazy(() => import("../paginas/Expediente").then((m) => ({ default: m.Expediente })));
const Historico = lazy(() => import("../paginas/Historico").then((m) => ({ default: m.Historico })));
const Resumen = lazy(() => import("../paginas/Resumen").then((m) => ({ default: m.Resumen })));
const Alarmas = lazy(() => import("../paginas/admin/Alarmas").then((m) => ({ default: m.Alarmas })));
const Equipos = lazy(() => import("../paginas/admin/Equipos").then((m) => ({ default: m.Equipos })));
const Lotes = lazy(() => import("../paginas/admin/Lotes").then((m) => ({ default: m.Lotes })));
const Recetas = lazy(() => import("../paginas/admin/Recetas").then((m) => ({ default: m.Recetas })));
const Usuarios = lazy(() => import("../paginas/admin/Usuarios").then((m) => ({ default: m.Usuarios })));

const clienteConsultas = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      refetchOnWindowFocus: true,
      // Un 401, 403 o 404 no se reintenta: reintentar no cambia la respuesta.
      retry: (intentos, error) => !(error instanceof ErrorApi && [401, 403, 404].includes(error.estado)) && intentos < 2,
    },
  },
});

/** Exige sesión. Sin sesión lleva al inicio de sesión; nunca guarda una URL de destino. */
function ConSesion({ children }: { children: ReactNode }) {
  const { sesion, cargando } = useSesion();
  if (cargando) return <Cargando filas={3} />;
  if (!sesion) return <Navigate to="/ingresar" replace />;
  return <>{children}</>;
}

/**
 * Oculta una pantalla a quien no tiene la capacidad. Es solo comodidad de
 * navegación: la autorización real la aplica el backend en cada solicitud.
 */
function Requiere({ capacidad, children }: { capacidad: Capacidad; children: ReactNode }) {
  const { puede } = useSesion();
  if (puede(capacidad)) return <Suspense fallback={<Cargando filas={5} />}>{children}</Suspense>;
  return (
    <Vacio icono={ShieldAlert} titulo="No tiene permisos para ver esta pantalla" accion={<Link to="/">Ir a mi inicio</Link>}>
      Si necesita acceso, pídalo al administrador del sistema.
    </Vacio>
  );
}

function Inicio() {
  const { sesion } = useSesion();
  return sesion ? <Navigate to={INICIO_POR_ROL[sesion.rol.codigo]} replace /> : null;
}

function NoEncontrado() {
  const { pathname } = useLocation();
  return (
    <Vacio titulo="Esta pantalla no existe" accion={<Link to="/">Volver al inicio</Link>}>
      No hay nada en {pathname}.
    </Vacio>
  );
}

export function Rutas() {
  return (
    <Routes>
      <Route path="/ingresar" element={<Ingresar />} />
      <Route
        element={
          <ConSesion>
            <Marco />
          </ConSesion>
        }
      >
        <Route index element={<Inicio />} />
        <Route path="planta" element={<Requiere capacidad="resultado_vigente"><Planta /></Requiere>} />
        <Route path="resumen" element={<Requiere capacidad="indicadores"><Resumen /></Requiere>} />
        <Route path="historico" element={<Requiere capacidad="historico"><Historico /></Requiere>} />
        <Route path="inspecciones/:id" element={<Requiere capacidad="detalle_inspeccion"><DetalleInspeccion /></Requiere>} />
        <Route path="expediente" element={<Requiere capacidad="expediente_lote"><Expediente /></Requiere>} />
        <Route path="expediente/:codigo" element={<Requiere capacidad="expediente_lote"><Expediente /></Requiere>} />
        <Route path="auditoria" element={<Requiere capacidad="bitacora_auditoria"><Auditoria /></Requiere>} />
        <Route path="configuracion/recetas" element={<Requiere capacidad="consultar_recetas"><Recetas /></Requiere>} />
        <Route path="configuracion/lotes" element={<Requiere capacidad="consultar_lotes"><Lotes /></Requiere>} />
        <Route path="configuracion/usuarios" element={<Requiere capacidad="administrar_usuarios"><Usuarios /></Requiere>} />
        <Route path="configuracion/alarmas" element={<Requiere capacidad="configurar_alarmas"><Alarmas /></Requiere>} />
        <Route path="configuracion/equipos" element={<Requiere capacidad="administrar_equipos"><Equipos /></Requiere>} />
        {/* Rutas de la versión anterior */}
        <Route path="indicadores" element={<Navigate to="/resumen" replace />} />
        <Route path="administracion/:seccion" element={<RedireccionAdministracion />} />
        <Route path="*" element={<NoEncontrado />} />
      </Route>
    </Routes>
  );
}

function RedireccionAdministracion() {
  const { pathname } = useLocation();
  return <Navigate to={pathname.replace("/administracion/", "/configuracion/")} replace />;
}

export function App() {
  return (
    <QueryClientProvider client={clienteConsultas}>
      <ProveedorSesion>
        <ProveedorNotificaciones>
          <BrowserRouter>
            <Rutas />
          </BrowserRouter>
        </ProveedorNotificaciones>
      </ProveedorSesion>
    </QueryClientProvider>
  );
}
