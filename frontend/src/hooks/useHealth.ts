import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";

import { api } from "../api/client";

/** Indica si la aplicación responde. Cuando vuelve, recarga lo que hay en pantalla. */
export function useIsOffline(): boolean {
  const queryClient = useQueryClient();
  const health = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 10_000, retry: false });
  const wasOffline = useRef(false);

  useEffect(() => {
    if (health.isError) wasOffline.current = true;
    else if (health.isSuccess && wasOffline.current) {
      wasOffline.current = false;
      void queryClient.invalidateQueries({ predicate: (query) => query.queryKey[0] !== "health" });
    }
  }, [health.isError, health.isSuccess, queryClient]);

  return health.isError;
}
