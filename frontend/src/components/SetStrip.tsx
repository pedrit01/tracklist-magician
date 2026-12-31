import type { Entry } from "../api/types";
import { formatTime, songText } from "../format";

interface Props {
  entries: Entry[];
  duration: number;
  keyOf: (entry: Entry) => string | number;
  onSelect: (entryId: number) => void;
}

/**
 * La sesión entera de un vistazo: cada canción ocupa lo que dura.
 *
 * Es un atajo para el ratón. Se oculta a los lectores de pantalla y al teclado
 * porque la lista de debajo dice lo mismo.
 */
export function SetStrip({ entries, duration, keyOf, onSelect }: Props) {
  const percent = (seconds: number) => `${(100 * seconds) / duration}%`;
  return (
    <div className="strip-frame" aria-hidden="true">
      <div className="strip">
        {entries.map((entry, index) => {
          // Una canción suena hasta que empieza la siguiente o acaba la sesión
          const end = entries[index + 1]?.position ?? duration;
          const name = entry.kind === "track" ? songText(entry) : entry.analyzed ? "Sin identificar" : "Sin analizar";
          return (
            <div key={keyOf(entry)} className={`block block-${entryState(entry)}`} onClick={() => onSelect(entry.id)}
              title={`${formatTime(entry.position)} ${name}`}
              style={{ left: percent(entry.position), width: percent(end - entry.position) }}>
              <span>{entry.title}</span>
            </div>
          );
        })}
      </div>
      <TimeScale duration={duration} />
    </div>
  );
}

const STEPS = [60, 300, 600, 900, 1800, 3600, 7200];

export function TimeScale({ duration }: { duration: number }) {
  const step = STEPS.find((seconds) => duration / seconds <= 6) ?? 7200;
  const marks = Array.from({ length: Math.floor(duration / step) + 1 }, (_, index) => index * step)
    // La última no cabe si está pegada al final
    .filter((seconds) => seconds <= duration * 0.94);
  return (
    <div className="scale">
      {marks.map((seconds) => (
        <span key={seconds} style={{ left: `${(100 * seconds) / duration}%` }}>{formatTime(seconds)}</span>
      ))}
    </div>
  );
}

export type EntryState = "pending" | "gap" | "doubtful" | "edited" | "confirmed" | "sure";

export function entryState(entry: Entry): EntryState {
  if (entry.kind === "unidentified") return entry.analyzed ? "gap" : "pending";
  if (entry.confidence === "doubtful") return "doubtful";
  if (entry.edited) return "edited";
  return entry.confirmed ? "confirmed" : "sure";
}
