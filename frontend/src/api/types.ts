// Datos de la API. Son los de src/web/schemas.py.

export type Platform = "youtube" | "soundcloud" | "mixcloud";
export type Precision = "fast" | "normal" | "thorough";
export type JobStatus = "queued" | "downloading" | "recognizing" | "completed" | "failed" | "cancelled";

export interface Health {
  version: string;
}

export interface Engine {
  name: string;
  label: string;
  is_paid: boolean;
  unavailable_reason: string | null;
  request_limit: number | null;
  seconds_per_request: number | null;
}

export interface Engines {
  engines: Engine[];
  precisions: { name: Precision; interval_seconds: number }[];
  default_engine: string;
  default_precision: Precision;
}

export interface Estimate {
  engine: string;
  precision: Precision;
  requests: number;
  max_requests: number;
  cost: number | null;
  max_cost: number | null;
  over_limit: boolean;
}

export interface SetInfo {
  platform: Platform;
  url: string;
  title: string;
  channel: string;
  duration: number;
  thumbnail_url: string | null;
}

export interface Preview extends SetInfo {
  existing_set_id: number | null;
  estimates: Estimate[];
}

export interface Job {
  id: number;
  engine: string;
  precision: Precision;
  status: JobStatus;
  error_code: string | null;
  error_message: string | null;
  queue_position: number | null;
  download_percent: number;
  /** Solo mientras se busca en la biblioteca. */
  library_percent: number | null;
  clips_done: number;
  clips_total: number;
  tracks_found: number;
  waiting: boolean;
  requests_per_clip: number;
}

export interface Entry {
  id: number;
  kind: "track" | "unidentified";
  position: number;
  end_position: number;
  /** False en los tramos por los que no se ha llegado a preguntar. */
  analyzed: boolean;
  artist: string;
  title: string;
  version: string;
  confidence: "sure" | "doubtful" | null;
  label: string | null;
  isrc: string | null;
  artwork_url: string | null;
  link: string | null;
  /** Archivo del usuario, desde su carpeta de música, si se ha reconocido con él. */
  library_path: string | null;
  /** Relación con el tracklist del autor. Null si no hay o no encaja. */
  list_status: "listed" | "unlisted" | "proposed" | "proposed_nearby" | null;
  edited: boolean;
  confirmed: boolean;
  can_restore: boolean;
  set_url: string;
}

/** El análisis del que sale el tracklist. */
export interface Analysis {
  job_id: number;
  engine: string;
  precision: Precision;
  /** Si no, el tracklist es lo que se ha encontrado hasta ahora. */
  is_complete: boolean;
  /** Parte del análisis que está hecha. */
  percent: number;
  /** Null si está en marcha. */
  finished_at: string | null;
}

export interface SetDetail extends SetInfo {
  id: number;
  /** El último, que puede estar en marcha o haber fallado. */
  job: Job | null;
  analysis: Analysis | null;
  has_edits: boolean;
  track_count: number;
  identified_percent: number | null;
  published_count: number;
  entries: Entry[];
}

export interface LibraryUpdate {
  files_done: number;
  /** Null mientras se recorre la carpeta. */
  files_total: number | null;
  seconds_left: number | null;
}

export interface Library {
  /** Null si no se ha configurado. */
  folder: string | null;
  /** El disco está conectado. */
  is_available: boolean;
  songs: number;
  pending: number;
  skipped: number;
  unreadable: number;
  updated_at: string | null;
  update: LibraryUpdate | null;
  /** Por qué se detuvo la última actualización. */
  problem: { code: string; message: string } | null;
}

export interface SongMatch {
  entry_id: number;
  position: number;
  artist: string;
  title: string;
  version: string;
}

export interface ArchivedSet {
  id: number;
  platform: Platform;
  title: string;
  channel: string;
  thumbnail_url: string | null;
  duration: number;
  status: JobStatus;
  error_message: string | null;
  analyzed_at: string;
  track_count: number;
  identified_percent: number | null;
  /** Null sin tracklist; menos de 100 si el análisis no terminó. */
  analyzed_percent: number | null;
  matches: SongMatch[];
}

export interface ArchivePage {
  items: ArchivedSet[];
  total: number;
  page: number;
  page_size: number;
}

export interface ArchiveQuery {
  q?: string;
  platform?: string;
  status?: string;
  sort?: string;
  order?: string;
  page?: number;
}

export interface AnalysisChoice {
  engine: string;
  precision: Precision;
}

export interface SongFields {
  position: number;
  title: string;
  artist: string;
  version: string;
}

export type ExportFormat = "csv" | "xlsx" | "txt";

export function isActive(status: JobStatus | undefined): boolean {
  return status === "queued" || status === "downloading" || status === "recognizing";
}
