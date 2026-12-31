import { useQuery } from "@tanstack/react-query";

import { api } from "../api/client";

const UPDATING_INTERVAL_MS = 2000;
const DISCONNECTED_INTERVAL_MS = 5000;

/** La biblioteca, al día mientras se actualiza o mientras se espera a que se conecte el disco. */
export function useLiveLibrary() {
  return useQuery({
    queryKey: ["library"],
    queryFn: api.library,
    refetchInterval: ({ state: { data: library } }) => {
      if (library?.update) return UPDATING_INTERVAL_MS;
      return library?.folder && !library.is_available ? DISCONNECTED_INTERVAL_MS : false;
    },
  });
}

/** Cuántas canciones hay en la biblioteca para buscar en ellas las de una sesión. */
export function useIndexedSongs(): number {
  const { data: library } = useQuery({ queryKey: ["library"], queryFn: api.library });
  return library?.folder ? library.songs : 0;
}
