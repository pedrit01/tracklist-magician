import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { api } from "../api/client";
import { type Job, type SetDetail, isActive } from "../api/types";

// Cada cuánto se consulta la sesión si no llegan los avisos del servidor
const POLL_INTERVAL_MS = 2000;

/** Una sesión, con el progreso de su análisis y las canciones que va encontrando. */
export function useLiveSet(id: number) {
  const queryClient = useQueryClient();
  const [failedJobId, setFailedJobId] = useState<number | null>(null);
  const set = useQuery({
    queryKey: ["set", id],
    queryFn: () => api.set(id),
    refetchInterval: ({ state }) => {
      const job = state.data?.job;
      return job && isActive(job.status) && failedJobId === job.id ? POLL_INTERVAL_MS : false;
    },
  });

  const job = set.data?.job;
  const liveJobId = job && isActive(job.status) && failedJobId !== job.id ? job.id : null;

  useEffect(() => {
    if (liveJobId === null) return;
    const events = new EventSource(api.jobEventsUrl(liveJobId));
    events.onmessage = (event) => {
      const updated = JSON.parse(event.data) as Job;
      if (isActive(updated.status)) {
        const known = queryClient.getQueryData<SetDetail>(["set", id])?.job;
        queryClient.setQueryData<SetDetail>(["set", id], (old) => old && { ...old, job: updated });
        // Con cada fragmento puede haber cambiado el tracklist, que no va en el aviso
        if (updated.clips_done !== known?.clips_done) void queryClient.invalidateQueries({ queryKey: ["set", id] });
      } else {
        events.close();
        // Ha terminado: hace falta el tracklist completo
        void queryClient.invalidateQueries({ queryKey: ["set", id] });
        void queryClient.invalidateQueries({ queryKey: ["sets"] });
      }
    };
    events.onerror = () => {
      events.close();
      setFailedJobId(liveJobId);
    };
    return () => events.close();
  }, [id, liveJobId, queryClient]);

  return set;
}
