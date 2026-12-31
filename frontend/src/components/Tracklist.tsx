import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { api } from "../api/client";
import type { Entry, SetDetail } from "../api/types";
import { count, songText } from "../format";
import { EntryForm } from "./EntryForm";
import { EntryRow } from "./EntryRow";
import { ErrorMessage } from "./ErrorMessage";
import { SetStrip, entryState } from "./SetStrip";

const needsReview = (entry: Entry) => ["gap", "doubtful"].includes(entryState(entry));

interface Props {
  set: SetDetail;
  readOnly: boolean;
}

export function Tracklist({ set, readOnly }: Props) {
  const queryClient = useQueryClient();
  const [onlyPending, setOnlyPending] = useState(false);
  const [adding, setAdding] = useState(false);
  const [removed, setRemoved] = useState<Entry | null>(null);
  const addButton = useRef<HTMLButtonElement>(null);
  const undoButton = useRef<HTMLButtonElement>(null);

  const reload = () => Promise.all([
    queryClient.invalidateQueries({ queryKey: ["set", set.id] }),
    queryClient.invalidateQueries({ queryKey: ["sets"] }),
  ]);
  const add = useMutation({ mutationFn: (song: Parameters<typeof api.addEntry>[1]) => api.addEntry(set.id, song) });
  const undo = useMutation({ mutationFn: (entry: Entry) => api.restoreEntry(entry.id) });

  // La fila que tenía el foco ya no está: pasa a "Deshacer"
  useEffect(() => { if (removed) undoButton.current?.focus(); }, [removed]);

  function closeForm() {
    add.reset();
    setAdding(false);
    addButton.current?.focus();
  }

  function goTo(entryId: number) {
    setOnlyPending(false);
    // Espera a que vuelva a estar en la lista, si el filtro la ocultaba
    requestAnimationFrame(() => document.getElementById(`entrada-${entryId}`)?.scrollIntoView({ block: "center" }));
  }

  // Durante el análisis, las entradas se rehacen con cada fragmento y cambia su número
  const keyOf = (entry: Entry) => (readOnly ? `${entry.position} ${entry.title}` : entry.id);
  const isPrevious = set.job !== null && set.analysis?.job_id !== set.job.id;
  const pending = set.entries.filter(needsReview).length;
  const shown = onlyPending ? set.entries.filter(needsReview) : set.entries;

  return (
    <section aria-labelledby="titulo-tracklist">
      <SetStrip entries={set.entries} duration={set.duration} keyOf={keyOf} onSelect={goTo} />
      <div className="list-header">
        <h2 id="titulo-tracklist">Tracklist</h2>
        <label className="choice">
          <input type="checkbox" checked={onlyPending} onChange={(event) => setOnlyPending(event.target.checked)} />
          Por revisar ({pending})
        </label>
        {!readOnly && (
          <button type="button" ref={addButton} aria-expanded={adding} onClick={() => setAdding(true)}>
            Añadir canción
          </button>
        )}
      </div>
      {readOnly && (
        <p className="message">
          {isPrevious ? "Es el tracklist del análisis anterior." : "Las canciones van apareciendo según se reconocen."}
          {" "}Podrás corregirlo cuando termine el análisis o si lo cancelas.
        </p>
      )}
      {adding && !readOnly && (
        <EntryForm label="Añadir canción" initial={{ position: 0, title: "", artist: "", version: "" }}
          duration={set.duration} busy={add.isPending} error={add.error} onCancel={closeForm}
          onSave={(song) => add.mutate(song, { onSuccess: () => { void reload(); closeForm(); } })} />
      )}

      {shown.length === 0 && onlyPending ? (
        <p className="empty">No queda nada por revisar.</p>
      ) : (
        <ol className="entries">
          {shown.map((entry) => (
            <EntryRow key={keyOf(entry)} entry={entry} duration={set.duration} opensAtMinute={set.platform !== "mixcloud"}
              readOnly={readOnly} onChanged={reload} onRemoved={setRemoved} />
          ))}
        </ol>
      )}

      <div role="status" className="notice-area">
        {removed && !readOnly && (
          <div className="notice">
            <p>Has quitado {songText(removed)}</p>
            <button type="button" ref={undoButton} disabled={undo.isPending}
              onClick={() => undo.mutate(removed, { onSuccess: () => { setRemoved(null); void reload(); addButton.current?.focus(); } })}>
              Deshacer
            </button>
            <button type="button" onClick={() => { setRemoved(null); addButton.current?.focus(); }}>Cerrar</button>
            <ErrorMessage error={undo.error} />
          </div>
        )}
      </div>
      <p className="visually-hidden" role="status">
        {onlyPending ? `${count(pending, "entrada", "entradas")} por revisar` : ""}
      </p>
    </section>
  );
}
