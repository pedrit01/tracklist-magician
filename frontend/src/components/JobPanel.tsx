import { useMutation, useQueryClient } from "@tanstack/react-query";

import { api } from "../api/client";
import type { Engine, Job } from "../api/types";
import { count, formatDuration } from "../format";
import { ErrorMessage } from "./ErrorMessage";

interface Props {
  setId: number;
  job: Job;
  engine?: Engine;
}

/** Progreso de un análisis en cola o en marcha. */
export function JobPanel({ setId, job, engine }: Props) {
  const queryClient = useQueryClient();
  const cancel = useMutation({
    mutationFn: () => api.cancelJob(job.id),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["set", setId] }),
  });

  return (
    <section className="job" aria-label="Progreso del análisis">
      {/* Solo se leen en voz alta los cambios de fase, no cada fragmento */}
      <div role="status"><h2>{phase(job)}</h2></div>
      {job.status !== "queued" && (
        <div className="meter" role="progressbar" aria-label={phase(job)} aria-valuemin={0} aria-valuemax={100}
          aria-valuenow={jobPercent(job)}>
          <div style={{ width: `${jobPercent(job)}%` }} />
        </div>
      )}
      <p>{details(job, engine)}</p>
      <button type="button" onClick={() => cancel.mutate()} disabled={cancel.isPending}>
        {cancel.isPending ? "Cancelando…" : "Cancelar análisis"}
      </button>
      <ErrorMessage error={cancel.error} />
    </section>
  );
}

/** Avance de la fase actual, de 0 a 100. */
export function jobPercent(job: Job): number {
  if (job.status === "downloading") return job.download_percent;
  return job.clips_total ? Math.floor((100 * job.clips_done) / job.clips_total) : 0;
}

export function phase(job: Job): string {
  if (job.status === "queued") return "En cola";
  return job.status === "downloading" ? "Descargando el audio" : "Reconociendo las canciones";
}

function details(job: Job, engine?: Engine): string {
  if (job.status === "queued") {
    return job.queue_position === 1
      ? "Es la siguiente. Empezará cuando termine el análisis en marcha."
      : `Está en el puesto ${job.queue_position} de la cola.`;
  }
  if (job.status === "downloading") return `${job.download_percent} % descargado`;

  const parts = [
    `${job.clips_done} de ${job.clips_total} fragmentos.`,
    `${count(job.tracks_found, "canción encontrada", "canciones encontradas")}.`,
  ];
  const pending = job.clips_total - job.clips_done;
  if (engine?.seconds_per_request && pending > 0) {
    parts.push(`Quedan unos ${formatDuration(pending * job.requests_per_clip * engine.seconds_per_request)}.`);
  }
  if (job.waiting) parts.push(`${engine?.label ?? "El motor"} ha pedido ir más despacio; sigue solo en unos segundos.`);
  return parts.join(" ");
}
