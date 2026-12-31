import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";

import { api } from "../api/client";
import type { Library, LibraryUpdate } from "../api/types";
import { ErrorMessage } from "../components/ErrorMessage";
import { Meter } from "../components/Meter";
import { count, formatDate, formatDuration } from "../format";
import { useDocumentTitle } from "../hooks/useDocumentTitle";
import { useLiveLibrary } from "../hooks/useLibrary";

/** La música del usuario: crear su índice, ponerlo al día y ver qué se ha quedado fuera. */
export function LibraryPage() {
  const { data: library, error, isPending, refetch } = useLiveLibrary();
  useDocumentTitle(library?.update ? `${updatePercent(library.update)} % ${title(library)}` : "Biblioteca");

  return (
    <div className="library">
      <h1>Biblioteca</h1>
      <p>
        Las sesiones se buscan primero en tu música. Los temas que tienes se reconocen aunque el DJ los acelere, y
        verás en qué archivo está cada uno.
      </p>
      {isPending && <p className="loading" role="status">Cargando…</p>}
      {library ? <Contents library={library} /> : <ErrorMessage error={error} onRetry={() => void refetch()} />}
    </div>
  );
}

const Contents = ({ library }: { library: Library }) =>
  library.folder === null ? <SetupSteps /> : <MusicFolder library={library} folder={library.folder} />;

function SetupSteps() {
  return (
    <section aria-labelledby="preparar-biblioteca">
      <h2 id="preparar-biblioteca">Indica dónde está tu música</h2>
      <ol className="steps">
        <li>
          <p>En la carpeta de la aplicación, escribe en el archivo <code>.env</code> la ruta completa de tu música:</p>
          <pre>TLM_MUSIC_DIR=/Volumes/MI_DISCO/Musica</pre>
          <p>Si no está en un disco externo, escribe la misma ruta también en <code>TLM_DISKS_DIR</code>.</p>
        </li>
        <li>
          <p>Si hay subcarpetas que no son canciones, añade sus nombres separados por comas:</p>
          <pre>TLM_MUSIC_EXCLUDE=Samples,Loops</pre>
        </li>
        <li>
          <p>Aplica el cambio y vuelve a esta página:</p>
          <pre>docker compose up -d</pre>
        </li>
      </ol>
      <p>La aplicación solo lee tus archivos. No los modifica, ni los envía a ningún sitio.</p>
    </section>
  );
}

function MusicFolder({ library, folder }: { library: Library; folder: string }) {
  const queryClient = useQueryClient();
  const reload = () => queryClient.invalidateQueries({ queryKey: ["library"] });
  const update = useMutation({ mutationFn: api.updateLibrary, onSettled: reload });
  const cancel = useMutation({ mutationFn: api.cancelLibraryUpdate, onSettled: reload });

  return (
    <>
      <p>Tu carpeta es <strong>{folder}</strong></p>
      <section className="job" aria-label="Índice de tu música">
        <div role="status"><h2>{title(library)}</h2></div>
        {library.update && <Meter label={title(library)} percent={updatePercent(library.update)} />}
        <p>{details(library)}</p>
        {/* El botón que se usa desaparece: el foco pasa al que lo sustituye */}
        {library.update ? (
          <button type="button" autoFocus={update.isSuccess} disabled={cancel.isPending} onClick={() => cancel.mutate()}>
            {cancel.isPending ? "Cancelando…" : "Cancelar"}
          </button>
        ) : (
          <>
            <StopReason library={library} />
            <button type="button" className="primary" autoFocus={cancel.isSuccess}
              disabled={update.isPending || !library.is_available} onClick={() => update.mutate()}>
              {updateName(library)}
            </button>
          </>
        )}
        <ErrorMessage error={update.error ?? cancel.error} />
      </section>
      <LeftOut library={library} />
    </>
  );
}

/** Por qué no se puede actualizar, o por qué se detuvo la última vez. */
function StopReason({ library }: { library: Library }): ReactNode {
  if (!library.is_available) {
    return (
      <p className="message message-warning">
        No se encuentra la carpeta. Conecta el disco para actualizar, o corrige la ruta en el archivo .env si ha
        cambiado. {library.songs > 0 && "Mientras tanto se siguen reconociendo las canciones indexadas."}
      </p>
    );
  }
  return library.problem && (
    <div role="alert" className="message message-error">
      <p>La última actualización se detuvo. {library.problem.message}.</p>
    </div>
  );
}

function LeftOut({ library }: { library: Library }) {
  const [open, setOpen] = useState(false);
  const unreadable = useQuery({
    queryKey: ["library", "unreadable", library.unreadable],
    queryFn: api.unreadableFiles,
    enabled: open,
  });

  return (
    <>
      {library.skipped > 0 && (
        <p>
          {count(library.skipped, "archivo", "archivos")} sin indexar por su duración: menos de 30 segundos o más de 20
          minutos. Suelen ser muestras y mezclas.
        </p>
      )}
      {library.unreadable > 0 && (
        <details onToggle={(event) => setOpen(event.currentTarget.open)}>
          <summary>
            {count(library.unreadable, "archivo que no se ha podido leer", "archivos que no se han podido leer")}
          </summary>
          <p>Comprueba si se oyen en un reproductor. Si los sustituyes, se probará otra vez al actualizar.</p>
          {unreadable.isLoading && <p className="loading">Cargando…</p>}
          <ErrorMessage error={unreadable.error} onRetry={() => void unreadable.refetch()} />
          <ul className="paths">{unreadable.data?.map((path) => <li key={path}>{path}</li>)}</ul>
        </details>
      )}
    </>
  );
}

const isNew = ({ songs, pending, updated_at }: Library) => !songs && !pending && !updated_at;

function title(library: Library): string {
  if (library.update) return library.update.files_total === null ? "Buscando archivos" : "Indexando tu música";
  if (isNew(library)) return "Falta crear el índice";
  if (library.pending) {
    return `${library.pending === 1 ? "Falta" : "Faltan"} ${count(library.pending, "archivo", "archivos")} por indexar`;
  }
  return count(library.songs, "canción", "canciones");
}

function details(library: Library): string {
  if (library.update) return updateDetails(library.update);
  if (isNew(library)) {
    return "Solo hay que hacerlo una vez. Con 30.000 canciones son unas 2 horas y 2 GB de espacio. Mientras tanto "
      + "puedes usar la aplicación, y si lo cancelas continuará donde estaba.";
  }
  if (library.pending) {
    return library.songs
      ? `Ya hay ${count(library.songs, "canción indexada, que se usa", "canciones indexadas, que se usan")} al analizar.`
      : "Hasta que haya canciones indexadas, las sesiones se analizan sin tu biblioteca.";
  }
  const updated = library.updated_at ? `Actualizada el ${formatDate(library.updated_at)}. ` : "";
  return `${updated}Cuando añadas, cambies o borres música, vuelve a actualizarla: solo se procesa lo que ha cambiado.`;
}

function updateDetails({ files_done, files_total, seconds_left }: LibraryUpdate): string {
  if (files_total === null) return "Se comprueba qué ha cambiado en tu carpeta.";
  const parts = [`${files_done.toLocaleString("es-ES")} de ${count(files_total, "archivo", "archivos")}.`];
  if (seconds_left !== null) parts.push(`Quedan unos ${formatDuration(seconds_left)}.`);
  parts.push("Puedes cerrar la página: sigue solo.");
  return parts.join(" ");
}

function updateName(library: Library): string {
  if (isNew(library)) return "Crear el índice";
  return library.pending ? "Continuar" : "Actualizar";
}

function updatePercent({ files_done, files_total }: LibraryUpdate): number {
  return files_total ? Math.floor((100 * files_done) / files_total) : 0;
}
