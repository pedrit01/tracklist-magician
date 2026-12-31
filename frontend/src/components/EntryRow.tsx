import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { api } from "../api/client";
import type { Entry } from "../api/types";
import { formatTime, songText } from "../format";
import { EntryForm } from "./EntryForm";
import { ErrorMessage } from "./ErrorMessage";
import { Icon, type IconName } from "./Icon";
import { ListNote } from "./ListNote";
import { type EntryState, entryState } from "./SetStrip";

const STATES: Record<EntryState, { label: string; icon: IconName }> = {
  sure: { label: "Segura", icon: "check" },
  confirmed: { label: "Confirmada", icon: "check" },
  edited: { label: "Corregida", icon: "pencil" },
  doubtful: { label: "Dudosa", icon: "question" },
  gap: { label: "Sin identificar", icon: "alert" },
  pending: { label: "Sin analizar", icon: "clock" },
};

interface Props {
  entry: Entry;
  duration: number;
  opensAtMinute: boolean;
  /** No se puede corregir mientras la sesión se analiza. */
  readOnly: boolean;
  onChanged: () => Promise<unknown>;
  onRemoved: (entry: Entry) => void;
}

/** Una canción o un tramo sin identificar, que se corrige en su sitio. */
export function EntryRow({ entry, duration, opensAtMinute, readOnly, onChanged, onRemoved }: Props) {
  const [editing, setEditing] = useState(false);
  const editButton = useRef<HTMLButtonElement>(null);
  const wasEditing = useRef(false);
  const change = useMutation({
    mutationFn: async (action: () => Promise<unknown>) => {
      await action();
      await onChanged();
    },
  });

  // Al cerrar el formulario, el teclado vuelve al botón que lo abrió
  useEffect(() => {
    if (wasEditing.current && !editing) editButton.current?.focus();
    wasEditing.current = editing;
  }, [editing]);

  const isGap = entry.kind === "unidentified";
  const name = isGap ? `tramo de ${formatTime(entry.position)}` : songText(entry);
  const state = STATES[entryState(entry)];
  const close = () => { change.reset(); setEditing(false); };
  const saveWith = (action: () => Promise<unknown>) => change.mutate(action, { onSuccess: () => setEditing(false) });
  const remove = () => change.mutate(() => api.removeEntry(entry.id), { onSuccess: () => onRemoved(entry) });

  return (
    <li id={`entrada-${entry.id}`} className={`entry entry-${entryState(entry)}`}>
      <a className="time" href={entry.set_url} target="_blank" rel="noreferrer"
        title={opensAtMinute ? "Abrir la sesión en este minuto" : "Abrir la sesión desde el principio"}>
        {formatTime(entry.position)}
        <span className="visually-hidden">
          {opensAtMinute ? ", abrir la sesión en este minuto" : ", abrir la sesión desde el principio"}
        </span>
      </a>
      {editing ? (
        <EntryForm label={isGap ? `Identificar ${name}` : `Editar ${name}`} duration={duration} busy={change.isPending}
          initial={{ position: entry.position, title: entry.title, artist: entry.artist, version: entry.version }}
          error={change.error} onCancel={close} onSave={(song) => saveWith(() => api.editEntry(entry.id, song))}>
          {entry.can_restore && (
            <button type="button" disabled={change.isPending} onClick={() => saveWith(() => api.restoreEntry(entry.id))}>
              Restaurar lo detectado
            </button>
          )}
          {!isGap && (
            <button type="button" className="danger" disabled={change.isPending} onClick={remove}>Quitar</button>
          )}
        </EntryForm>
      ) : (
        <>
          <div className="song">
            {isGap ? <p className="song-title">Hasta {formatTime(entry.end_position)}</p> : <Song entry={entry} />}
          </div>
          <p className="state"><Icon name={state.icon} />{state.label}</p>
          {!readOnly && (
            <div className="actions">
              {entry.confidence === "doubtful" && (
                <button type="button" aria-label={`Confirmar ${name}`} disabled={change.isPending}
                  // El botón desaparece al confirmar: el foco pasa al de al lado
                  onClick={() => change.mutate(() => api.confirmEntry(entry.id), { onSuccess: () => editButton.current?.focus() })}>
                  Confirmar
                </button>
              )}
              <button type="button" ref={editButton} aria-label={`${isGap ? "Identificar" : "Editar"} ${name}`}
                onClick={() => setEditing(true)}>
                {isGap ? "Identificar" : "Editar"}
              </button>
            </div>
          )}
          <ErrorMessage error={change.error} />
        </>
      )}
    </li>
  );
}

function Song({ entry }: { entry: Entry }) {
  const recording = [entry.label, entry.isrc && `ISRC ${entry.isrc}`].filter(Boolean).join(", ");
  return (
    <>
      {entry.artwork_url && <img src={entry.artwork_url} alt="" loading="lazy" width={44} height={44} />}
      <div>
        <p className="song-title">{entry.title}{entry.version && <span className="version"> ({entry.version})</span>}</p>
        {entry.artist && <p className="song-artist">{entry.artist}</p>}
        {(recording || entry.link) && (
          <p className="recording">
            {recording} {entry.link && <a href={entry.link} target="_blank" rel="noreferrer">Ficha de la canción</a>}
          </p>
        )}
        {entry.library_path && (
          <p className="recording"><strong className="owned">En tu biblioteca</strong> {entry.library_path}</p>
        )}
        <ListNote entry={entry} />
      </div>
    </>
  );
}
