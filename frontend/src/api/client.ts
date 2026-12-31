import type {
  AnalysisChoice, ArchivePage, ArchiveQuery, Engines, Entry, ExportFormat, Health, Job, Library, Preview, SetDetail,
  SongFields,
} from "./types";

/** Error de la API, con su mensaje para el usuario. El estado 0 es que no hay conexión. */
export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) {
    super(message);
  }
}

// Sin límite, una petición sin respuesta se quedaría colgada minutos
const TIMEOUT_MS = 15_000;
const HEALTH_TIMEOUT_MS = 5_000;
// Consultar la sesión en su plataforma puede tardar hasta 30 segundos
const PLATFORM_TIMEOUT_MS = 60_000;
// Al cancelar se espera a que pare el trabajo en curso
const CANCEL_TIMEOUT_MS = 30_000;

interface Options {
  method?: string;
  body?: unknown;
  timeout?: number;
  signal?: AbortSignal;
}

async function request(path: string, { method = "GET", body, timeout = TIMEOUT_MS, signal }: Options = {}): Promise<Response> {
  const limit = AbortSignal.timeout(timeout);
  let response: Response;
  try {
    response = await fetch(path, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: signal ? AbortSignal.any([signal, limit]) : limit,
    });
  } catch {
    throw new ApiError(0, "offline", "No se puede conectar con la aplicación. Comprueba que está en marcha");
  }
  if (!response.ok) throw await readError(response);
  return response;
}

async function readError(response: Response): Promise<ApiError> {
  try {
    const { code, message } = await response.json();
    return new ApiError(response.status, code, message);
  } catch {
    return new ApiError(response.status, "unknown", `La aplicación ha respondido con el error ${response.status}`);
  }
}

async function json<T>(path: string, options?: Options): Promise<T> {
  return (await request(path, options)).json() as Promise<T>;
}

function query(values: object): string {
  const present = Object.entries(values).filter(([, value]) => value !== undefined && value !== "");
  return present.length ? `?${new URLSearchParams(present.map(([key, value]) => [key, String(value)]))}` : "";
}

export const api = {
  health: () => json<Health>("/api/health", { timeout: HEALTH_TIMEOUT_MS }),
  engines: () => json<Engines>("/api/engines"),

  preview: (url: string, signal?: AbortSignal) =>
    json<Preview>("/api/preview", { method: "POST", body: { url }, timeout: PLATFORM_TIMEOUT_MS, signal }),
  createSet: (url: string, choice: AnalysisChoice) =>
    json<SetDetail>("/api/sets", { method: "POST", body: { url, ...choice }, timeout: PLATFORM_TIMEOUT_MS }),

  sets: (filters: ArchiveQuery) => json<ArchivePage>(`/api/sets${query(filters)}`),
  set: (id: number) => json<SetDetail>(`/api/sets/${id}`),
  deleteSet: (id: number) => request(`/api/sets/${id}`, { method: "DELETE" }),

  analyzeAgain: (id: number, choice: Partial<AnalysisChoice> = {}, discardEdits = false) =>
    json<Job>(`/api/sets/${id}/jobs`, { method: "POST", body: { ...choice, discard_edits: discardEdits } }),
  cancelJob: (id: number) => json<Job>(`/api/jobs/${id}/cancel`, { method: "POST", timeout: CANCEL_TIMEOUT_MS }),
  jobEventsUrl: (id: number) => `/api/jobs/${id}/events`,

  addEntry: (setId: number, song: SongFields) =>
    json<Entry>(`/api/sets/${setId}/entries`, { method: "POST", body: song }),
  editEntry: (id: number, song: SongFields) => json<Entry>(`/api/entries/${id}`, { method: "PATCH", body: song }),
  confirmEntry: (id: number) => json<Entry>(`/api/entries/${id}`, { method: "PATCH", body: { confirmed: true } }),
  removeEntry: (id: number) => request(`/api/entries/${id}`, { method: "DELETE" }),
  restoreEntry: (id: number) => json<Entry>(`/api/entries/${id}/restore`, { method: "POST" }),

  library: () => json<Library>("/api/library"),
  unreadableFiles: () => json<string[]>("/api/library/unreadable"),
  updateLibrary: () => json<Library>("/api/library/update", { method: "POST" }),
  cancelLibraryUpdate: () => json<Library>("/api/library/cancel", { method: "POST", timeout: CANCEL_TIMEOUT_MS }),

  exportUrl: (setId: number, format: ExportFormat, includeDoubtful = true) =>
    `/api/sets/${setId}/export${query({ format, include_doubtful: includeDoubtful })}`,
  tracklistText: async (setId: number) => (await request(api.exportUrl(setId, "txt"))).text(),
};
