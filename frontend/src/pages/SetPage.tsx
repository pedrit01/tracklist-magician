import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams } from "react-router";

import { ApiError, api } from "../api/client";
import { type Engine, type Job, type SetDetail, isActive } from "../api/types";
import { ErrorMessage } from "../components/ErrorMessage";
import { JobPanel, jobPercent, phase } from "../components/JobPanel";
import { SetActions } from "../components/SetActions";
import { Thumbnail } from "../components/SetList";
import { Tracklist } from "../components/Tracklist";
import { UpdateHelp } from "../components/UpdateHelp";
import { PLATFORM_NAMES, PRECISION_NAMES, count, formatDate, formatDuration } from "../format";
import { useDocumentTitle } from "../hooks/useDocumentTitle";
import { useLiveSet } from "../hooks/useLiveSet";
import { NotFoundPage } from "./NotFoundPage";

export function SetPage() {
  const id = Number(useParams().id);
  return Number.isSafeInteger(id) && id > 0 ? <ExistingSet key={id} id={id} /> : <MissingSet />;
}

const MissingSet = () => <NotFoundPage message="Esta sesión no existe" />;

function ExistingSet({ id }: { id: number }) {
  const { data: set, error, isPending, refetch } = useLiveSet(id);
  const engines = useQuery({ queryKey: ["engines"], queryFn: api.engines });
  useDocumentTitle(set && tabTitle(set));

  if (error instanceof ApiError && error.status === 404) return <MissingSet />;
  if (isPending) return <p className="loading" role="status">Cargando la sesión…</p>;
  if (!set) return <ErrorMessage error={error} onRetry={() => void refetch()} />;

  const engine = (name?: string) => engines.data?.engines.find((item) => item.name === name);
  const job = set.job;
  const analyzing = job !== null && isActive(job.status);

  return (
    <article className="set">
      <SetHeader set={set} engine={engine(set.analysis?.engine)} />
      {analyzing && <JobPanel setId={id} job={job} engine={engine(job.engine)} />}
      {job && (job.status === "failed" || job.status === "cancelled") && <StoppedJob set={set} />}
      <SetActions set={set} busy={analyzing} />
      {set.analysis && <Tracklist set={set} readOnly={analyzing} />}
    </article>
  );
}

function tabTitle(set: SetDetail): string {
  if (!set.job || !isActive(set.job.status)) return set.title;
  return set.job.status === "queued" ? `En cola: ${set.title}` : `${jobPercent(set.job)} % ${phase(set.job)}: ${set.title}`;
}

function SetHeader({ set, engine }: { set: SetDetail; engine?: Engine }) {
  const { analysis } = set;
  return (
    <header className="set-header">
      <Thumbnail url={set.thumbnail_url} />
      <div>
        <h1>{set.title}</h1>
        <p>
          {[set.channel, formatDuration(set.duration)].filter(Boolean).join(", ")}. <a href={set.url} target="_blank"
            rel="noreferrer">Abrir en {PLATFORM_NAMES[set.platform]}</a>
        </p>
        {analysis?.finished_at && (
          <p>
            <strong>{resultSummary(set)}</strong> {
            analysis.is_complete ? "Analizada" : `Analizada al ${analysis.percent} %`} el {
            formatDate(analysis.finished_at)} con {engine?.label ?? analysis.engine}, precisión {
            PRECISION_NAMES[analysis.precision].toLowerCase()}.
          </p>
        )}
        {set.published_count > 0 && (
          <p>El autor publica un tracklist de {set.published_count} canciones, que se compara con lo reconocido.</p>
        )}
      </div>
    </header>
  );
}

function resultSummary(set: SetDetail): string {
  const songs = count(set.track_count, "canción", "canciones");
  // A medias, lo identificado confundiría: la lista del autor puede cubrir lo que falta por analizar
  return set.analysis?.is_complete ? `${songs}, ${set.identified_percent} % de la sesión identificado.` : `${songs}.`;
}

function stoppedTitle(job: Job): string {
  const title = job.status === "cancelled" ? "Has cancelado el análisis" : "El análisis ha fallado";
  // Con todos los fragmentos de la primera pasada falta la segunda: aún no es el 100 %
  return job.clips_done > 0 ? `${title} al ${Math.min(99, jobPercent(job))} %` : title;
}

/** El último análisis no terminó: por qué, qué ha dado tiempo a encontrar y cómo continuarlo. */
function StoppedJob({ set }: { set: SetDetail }) {
  const queryClient = useQueryClient();
  const job = set.job!;
  const hasStarted = job.clips_done > 0;
  const isShown = set.analysis?.job_id === job.id;
  const retry = useMutation({
    mutationFn: () => api.analyzeAgain(set.id, {}, set.has_edits),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["set", set.id] }),
  });

  return (
    <section className="message message-warning" aria-labelledby="analisis-parado">
      <h2 id="analisis-parado">{stoppedTitle(job)}</h2>
      {job.error_message && <p>{job.error_message}.</p>}
      <UpdateHelp errorCode={job.error_code} />
      {isShown && <p>Debajo tienes lo que ha encontrado. Si lo continúas, solo se analizará lo que falta.</p>}
      {set.analysis && !isShown && <p>Debajo sigue el tracklist del análisis anterior.</p>}
      {set.has_edits && <p>{isShown ? "Al continuar" : "Si continúas y termina bien,"} perderás tus correcciones.</p>}
      <button type="button" className="primary" disabled={retry.isPending} onClick={() => retry.mutate()}>
        {hasStarted ? "Continuar el análisis" : "Reintentar"}
      </button>
      <ErrorMessage error={retry.error} />
    </section>
  );
}
