import { useQuery } from "@tanstack/react-query";

import { api } from "./cliente";
import type { Catalogos } from "./tipos";

/** Listas para los filtros. Cambian poco: se reutilizan cinco minutos. */
export function useCatalogos() {
  return useQuery({
    queryKey: ["catalogos"],
    queryFn: () => api<Catalogos>("/catalogos/"),
    staleTime: 5 * 60_000,
  });
}
