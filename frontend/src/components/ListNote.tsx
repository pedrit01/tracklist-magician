import type { Entry } from "../api/types";

const NOTES: Partial<Record<NonNullable<Entry["list_status"]>, string>> = {
  unlisted: "No está en la lista del autor",
  proposed: "De la lista del autor, sin reconocer",
  proposed_nearby: "De la lista del autor, sin reconocer. Minuto aproximado",
};

/** Relación con el tracklist que publica el autor, solo si hay algo que revisar. */
export function ListNote({ entry }: { entry: Entry }) {
  const note = entry.list_status && NOTES[entry.list_status];
  return note ? <p className="list-note">{note}</p> : null;
}
