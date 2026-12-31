import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router";

import { api } from "../api/client";
import { type AnalysisChoice, type Engines, type Preview, isActive } from "../api/types";
import { AnalysisOptions, CostNotice, LibraryNotice, duration, findEstimate } from "../components/AnalysisOptions";
import { ErrorMessage } from "../components/ErrorMessage";
import { SetList, Thumbnail } from "../components/SetList";
import { PLATFORM_NAMES, PRECISION_NAMES, formatDuration } from "../format";
import { useDebounced } from "../hooks/useDebounced";
import { useDocumentTitle } from "../hooks/useDocumentTitle";
import { useIndexedSongs } from "../hooks/useLibrary";

const LOOKS_LIKE_A_LINK = /^https?:\/\/[^\s/]+\.[^\s/]+\/\S+$/i;

export function HomePage() {
  useDocumentTitle();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [text, setText] = useState("");
  const [chosen, setChosen] = useState<AnalysisChoice | null>(null);
  const [incomplete, setIncomplete] = useState(false);

  const link = text.trim();
  const settledLink = useDebounced(link, 400);
  const engines = useQuery({ queryKey: ["engines"], queryFn: api.engines });
  const preview = useQuery({
    queryKey: ["preview", settledLink],
    queryFn: ({ signal }) => api.preview(settledLink, signal),
    enabled: LOOKS_LIKE_A_LINK.test(settledLink),
    retry: false,
    staleTime: 60_000,
  });
  // Mientras se escribe otro enlace, la vista previa del anterior ya no vale
  const found = link === settledLink ? preview.data : undefined;
  const choice = chosen ?? (engines.data && { engine: engines.data.default_engine, precision: engines.data.default_precision });

  const analyze = useMutation({
    mutationFn: () => api.createSet(settledLink, choice!),
    onSuccess: (set) => {
      queryClient.setQueryData(["set", set.id], set);
      void queryClient.invalidateQueries({ queryKey: ["sets"] });
      void navigate(`/sesiones/${set.id}`);
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!LOOKS_LIKE_A_LINK.test(link)) setIncomplete(true);
    else if (found?.existing_set_id) void navigate(`/sesiones/${found.existing_set_id}`);
    else if (found && choice && !analyze.isPending) analyze.mutate();
  }

  const problem = incomplete ? "Pega el enlace completo, el que empieza por https://"
    : link === settledLink ? preview.error?.message : undefined;

  return (
    <>
      <form className="submit-link" onSubmit={submit} noValidate>
        <h1><label htmlFor="enlace">Pega el enlace de una sesión</label></h1>
        <p id="enlace-ayuda">De YouTube, SoundCloud o Mixcloud. Obtendrás las canciones que suenan y en qué minuto.</p>
        <input id="enlace" type="url" inputMode="url" autoComplete="off" spellCheck={false} autoFocus value={text}
          placeholder="https://" aria-invalid={problem ? true : undefined}
          aria-describedby={problem ? "enlace-error" : "enlace-ayuda"}
          onChange={(event) => { setText(event.target.value); setIncomplete(false); analyze.reset(); }} />
        <div role="alert">{problem && <p id="enlace-error" className="field-error">{problem}</p>}</div>
        <div role="status">{preview.isFetching && <p className="loading">Buscando la sesión…</p>}</div>
        {found && choice && engines.data && (
          <FoundSet preview={found} engines={engines.data} choice={choice} onChange={setChosen} busy={analyze.isPending} />
        )}
        <ErrorMessage error={analyze.error ?? engines.error} />
      </form>
      <LatestSets />
    </>
  );
}

interface FoundSetProps {
  preview: Preview;
  engines: Engines;
  choice: AnalysisChoice;
  onChange: (choice: AnalysisChoice) => void;
  busy: boolean;
}

function FoundSet({ preview, engines, choice, onChange, busy }: FoundSetProps) {
  const engine = engines.engines.find((item) => item.name === choice.engine);
  const estimate = findEstimate(preview.estimates, choice);
  const songs = useIndexedSongs();
  const data = [preview.channel, PLATFORM_NAMES[preview.platform], formatDuration(preview.duration)];

  return (
    <section className="found" aria-label="Sesión encontrada">
      <Thumbnail url={preview.thumbnail_url} />
      <div>
        <h2>{preview.title}</h2>
        <p>{data.filter(Boolean).join(", ")}</p>
        {preview.existing_set_id ? (
          <>
            <p>Ya la has analizado.</p>
            <Link className="button primary" to={`/sesiones/${preview.existing_set_id}`}>Ver su tracklist</Link>
          </>
        ) : (
          <>
            <LibraryNotice />
            <p>{duration(engine, estimate, songs)} Puedes cerrar la página: el análisis sigue solo.</p>
            <CostNotice engine={engine} estimate={estimate} />
            <button type="submit" className="primary" disabled={busy || estimate?.over_limit}>
              {busy ? "Preparando el análisis…" : "Analizar"}
            </button>
            <details>
              <summary>Opciones: precisión {PRECISION_NAMES[choice.precision].toLowerCase()}, {engine?.label}</summary>
              <AnalysisOptions engines={engines} estimates={preview.estimates} choice={choice} onChange={onChange} />
            </details>
          </>
        )}
      </div>
    </section>
  );
}

function LatestSets() {
  const latest = useQuery({
    queryKey: ["sets", {}],
    queryFn: () => api.sets({}),
    refetchInterval: ({ state }) => (state.data?.items.some((set) => isActive(set.status)) ? 5000 : false),
  });

  return (
    <section aria-labelledby="ultimas" className="latest">
      <h2 id="ultimas">Últimas sesiones</h2>
      {latest.isPending && <p className="loading">Cargando…</p>}
      <ErrorMessage error={latest.error} onRetry={() => void latest.refetch()} />
      {latest.data?.total === 0 && <p>Aquí aparecerán las sesiones que analices.</p>}
      {latest.data && <SetList sets={latest.data.items.slice(0, 5)} heading="h3" />}
      {latest.data && latest.data.total > 5 && (
        <p><Link to="/sesiones">Ver el historial, {latest.data.total} sesiones</Link></p>
      )}
    </section>
  );
}
