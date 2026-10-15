import { useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router";

import { api } from "../api/cliente";
import type { DetalleInspeccion as Detalle } from "../api/tipos";
import { FichaInspeccion } from "../componentes/FichaInspeccion";
import { CabeceraPagina, Cargando, MensajeError, Tarjeta } from "../componentes/ui";
import { useSesion } from "../sesion/SesionContexto";

/** Ficha completa de una inspección. Registro de solo lectura. */
export function DetalleInspeccion() {
  const id = Number(useParams().id);
  const navegar = useNavigate();
  const { puede } = useSesion();
  const consulta = useQuery({
    queryKey: ["inspeccion", id],
    queryFn: () => api<Detalle>(`/inspecciones/${id}/`),
    enabled: Boolean(id),
  });

  if (consulta.isPending) return <Cargando filas={8} />;
  if (consulta.isError) return <MensajeError error={consulta.error} />;
  const d = consulta.data;

  return (
    <div className="pagina" style={{ maxWidth: 760 }}>
      <CabeceraPagina
        titulo={`Gatillo ${d.numero_gatillo}`}
        descripcion={`Lote ${d.lote}, receta ${d.receta}. El registro no se edita ni se elimina.`}
        acciones={
          <>
            <button type="button" className="boton boton--fantasma" onClick={() => navegar(-1)}>
              <ArrowLeft size={16} aria-hidden="true" />
              Volver
            </button>
            {puede("expediente_lote") && (
              <Link className="boton boton--secundario" to={`/expediente/${encodeURIComponent(d.lote)}`}>
                Expediente del lote
              </Link>
            )}
          </>
        }
      />
      <Tarjeta>
        <div className="pila" style={{ gap: 28 }}>
          <FichaInspeccion detalle={d} />
        </div>
      </Tarjeta>
    </div>
  );
}
