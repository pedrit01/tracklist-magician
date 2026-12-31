import { type FormEvent, type KeyboardEvent, type ReactNode, useId, useState } from "react";

import type { SongFields } from "../api/types";
import { formatTime, parseTime } from "../format";
import { ErrorMessage } from "./ErrorMessage";

interface Props {
  label: string;
  initial: SongFields;
  duration: number;
  busy: boolean;
  error: Error | null;
  onSave: (song: SongFields) => void;
  onCancel: () => void;
  /** Otras acciones, junto a Guardar y Cancelar. */
  children?: ReactNode;
}

/** Datos de una canción. Intro guarda y Escape cancela. */
export function EntryForm({ label, initial, duration, busy, error, onSave, onCancel, children }: Props) {
  const id = useId();
  const [song, setSong] = useState(initial);
  const [time, setTime] = useState(formatTime(initial.position));
  const [problems, setProblems] = useState<{ title?: string; time?: string }>({});

  function submit(event: FormEvent) {
    event.preventDefault();
    const position = parseTime(time);
    const found = {
      title: song.title.trim() ? undefined : "Escribe el título",
      time: position === null ? "Escríbelo así: 4:30 o 1:02:00"
        : position > duration ? `La sesión dura ${formatTime(duration)}` : undefined,
    };
    setProblems(found);
    if (found.title || found.time) {
      document.getElementById(`${id}-${found.title ? "title" : "time"}`)?.focus();
    } else {
      onSave({ ...song, position: position! });
    }
  }

  function handleKey(event: KeyboardEvent) {
    if (event.key === "Escape") {
      event.stopPropagation();
      onCancel();
    }
  }

  const text = (name: "title" | "artist" | "version") => ({
    id: `${id}-${name}`, value: song[name], maxLength: 500, autoComplete: "off",
    onChange: (event: { target: HTMLInputElement }) => setSong({ ...song, [name]: event.target.value }),
  });
  const invalid = (name: "title" | "time") => problems[name]
    ? { "aria-invalid": true, "aria-describedby": `${id}-${name}-error` } : {};

  return (
    <form className="entry-form" aria-label={label} onSubmit={submit} onKeyDown={handleKey} noValidate>
      <div className="field field-title">
        <label htmlFor={`${id}-title`}>Título</label>
        <input {...text("title")} {...invalid("title")} autoFocus />
        {problems.title && <p id={`${id}-title-error`} className="field-error">{problems.title}</p>}
      </div>
      <div className="field">
        <label htmlFor={`${id}-artist`}>Artista</label>
        <input {...text("artist")} />
      </div>
      <div className="field">
        <label htmlFor={`${id}-version`}>Versión</label>
        <input {...text("version")} />
      </div>
      <div className="field field-time">
        <label htmlFor={`${id}-time`}>Minuto</label>
        <input id={`${id}-time`} value={time} autoComplete="off" onChange={(event) => setTime(event.target.value)}
          {...invalid("time")} />
        {problems.time && <p id={`${id}-time-error`} className="field-error">{problems.time}</p>}
      </div>
      <div className="actions">
        <button type="submit" className="primary" disabled={busy}>Guardar</button>
        <button type="button" onClick={onCancel}>Cancelar</button>
        {children}
      </div>
      <ErrorMessage error={error} />
    </form>
  );
}
