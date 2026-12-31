// Cómo se escriben los datos en pantalla, siempre en formato de España.

import type { Entry, JobStatus, Platform, Precision } from "./api/types";

export const PLATFORM_NAMES: Record<Platform, string> = {
  youtube: "YouTube", soundcloud: "SoundCloud", mixcloud: "Mixcloud",
};

export const PRECISION_NAMES: Record<Precision, string> = {
  fast: "Rápida", normal: "Normal", thorough: "Exhaustiva",
};

export const STATUS_NAMES: Record<JobStatus, string> = {
  queued: "En cola", downloading: "Descargando", recognizing: "Reconociendo",
  completed: "Terminada", failed: "Fallida", cancelled: "Cancelada",
};

/** 270 → "04:30"; 3720 → "1:02:00". Igual que en la exportación. */
export function formatTime(seconds: number): string {
  const total = Math.floor(seconds);
  const pad = (value: number) => String(value).padStart(2, "0");
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  return hours ? `${hours}:${pad(minutes)}:${pad(total % 60)}` : `${pad(minutes)}:${pad(total % 60)}`;
}

/** "4:30" → 270; "1:02:00" → 3720. `null` si no es un minuto. */
export function parseTime(text: string): number | null {
  const match = /^(?:(\d{1,2}):)?(\d{1,3}):([0-5]\d)$/.exec(text.trim());
  if (!match) return null;
  const [, hours, minutes, seconds] = match;
  if (hours && Number(minutes) > 59) return null;
  return Number(hours ?? 0) * 3600 + Number(minutes) * 60 + Number(seconds);
}

/** Duración aproximada en palabras: "45 min", "1 h 30 min". */
export function formatDuration(seconds: number): string {
  const minutes = Math.max(1, Math.round(seconds / 60));
  const hours = Math.floor(minutes / 60);
  if (!hours) return `${minutes} min`;
  return minutes % 60 ? `${hours} h ${minutes % 60} min` : `${hours} h`;
}

/** Más de diez minutos no se pueden prometer al minuto. */
export function formatEstimate(seconds: number): string {
  return formatDuration(seconds > 600 ? Math.round(seconds / 300) * 300 : seconds);
}

/** Entre lo que dura la pasada principal y lo que dura si hace falta repasarlo todo. */
export function formatTimeRange(shortest: number, longest: number): string {
  const [from, to] = [formatEstimate(shortest), formatEstimate(longest)];
  return from === to ? `unos ${from}` : `entre ${from} y ${to}`;
}

const dollars = new Intl.NumberFormat("es-ES", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** 0.6 → "0,60 $". */
export function formatCost(cost: number): string {
  return `${dollars.format(cost)} $`;
}

const dates = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "long", year: "numeric" });

export function formatDate(iso: string): string {
  return dates.format(new Date(iso));
}

export function songText(song: Pick<Entry, "artist" | "title" | "version">): string {
  const name = song.artist ? `${song.artist} - ${song.title}` : song.title;
  return song.version ? `${name} (${song.version})` : name;
}

export function count(number: number, one: string, many: string): string {
  return `${number.toLocaleString("es-ES")} ${number === 1 ? one : many}`;
}
