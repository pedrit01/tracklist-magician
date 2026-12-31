"""
Datos que entran y salen de la API.
"""

import sqlite3
from typing import Annotated, Optional

from pydantic import BaseModel, ConfigDict, Field

from src.core.models import Confidence, EntryKind, ListStatus
from src.core.sampling import Precision
from src.sources.downloader import SetInfo
from src.sources.links import MAX_LINK_LENGTH, Platform, link_at
from src.web.archive import ArchivedSet, ArchivePage
from src.web.jobs import JobSnapshot
from src.web.store import JobStatus, StoredJob

# Los números de SQLite tienen un máximo; la sesión más larga queda muy por debajo
Seconds = Annotated[int, Field(ge=0, le=10**9)]
SongText = Annotated[str, Field(max_length=500)]


class Schema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Entrada ---------------------------------------------------------------------

class PreviewRequest(BaseModel):
    # Con margen: el mensaje de enlace demasiado largo lo da `parse_link`
    url: str = Field(max_length=2 * MAX_LINK_LENGTH)


class NewSet(PreviewRequest):
    engine: str = "shazam"
    precision: Precision = Precision.NORMAL


class NewJob(BaseModel):
    """Sin motor o precisión, los del último análisis."""

    engine: Optional[str] = None
    precision: Optional[Precision] = None
    discard_edits: bool = False


class NewEntry(BaseModel):
    position: Seconds
    title: SongText
    artist: SongText = ""
    version: SongText = ""


class EntryPatch(BaseModel):
    position: Optional[Seconds] = None
    title: Optional[SongText] = None
    artist: Optional[SongText] = None
    version: Optional[SongText] = None
    confirmed: bool = False


# --- Salida ------------------------------------------------------------------------

class EngineOut(Schema):
    name: str
    label: str
    is_paid: bool
    unavailable_reason: Optional[str]
    price_per_1000: Optional[float]
    request_limit: Optional[int]
    seconds_per_request: Optional[float]


class PrecisionOut(BaseModel):
    name: Precision
    interval_seconds: int


class EnginesOut(BaseModel):
    engines: list[EngineOut]
    precisions: list[PrecisionOut]
    default_engine: str
    default_precision: Precision


class EstimateOut(Schema):
    engine: str
    precision: Precision
    requests: int
    max_requests: int
    cost: Optional[float]
    max_cost: Optional[float]
    over_limit: bool


class SetInfoOut(Schema):
    platform: Platform
    url: str
    title: str
    channel: str
    duration: float
    thumbnail_url: Optional[str]


class PreviewOut(SetInfoOut):
    existing_set_id: Optional[int]
    estimates: list[EstimateOut]


class JobOut(BaseModel):
    id: int
    set_id: int
    engine: str
    precision: Precision
    status: JobStatus
    error_code: Optional[str]
    error_message: Optional[str]
    queue_position: Optional[int]
    download_percent: int
    library_percent: Optional[int]     # solo mientras se busca en la biblioteca
    clips_done: int
    clips_total: int
    tracks_found: int
    waiting: bool
    requests_per_clip: float
    created_at: str
    started_at: Optional[str]
    finished_at: Optional[str]

    @classmethod
    def from_snapshot(cls, snapshot: JobSnapshot) -> "JobOut":
        return cls(**vars(snapshot.job), **vars(snapshot.live), queue_position=snapshot.queue_position)


class EntryOut(BaseModel):
    id: int
    kind: EntryKind
    position: int
    end_position: int
    analyzed: bool                     # False en los tramos por los que no se ha llegado a preguntar
    artist: str
    title: str
    version: str
    confidence: Optional[Confidence]
    detections: int
    label: Optional[str]
    isrc: Optional[str]
    artwork_url: Optional[str]
    link: Optional[str]
    # Archivo del usuario, desde la carpeta de música, si se ha reconocido con él
    library_path: Optional[str]
    # Relación con el tracklist del autor. None si no hay o no encaja
    list_status: Optional[ListStatus]
    edited: bool
    confirmed: bool
    # Sin datos del motor (la añadió el usuario) no se puede restaurar
    can_restore: bool
    # La sesión original, en este minuto si la plataforma lo permite
    set_url: str

    @classmethod
    def from_row(cls, row: sqlite3.Row, info: SetInfo) -> "EntryOut":
        changed = bool(row["edited"] or row["confirmed"])
        return cls(**{name: row[name] for name in cls.model_fields if name in row.keys()},
                   can_restore=changed and row["original_json"] is not None,
                   set_url=link_at(info.platform, info.url, row["position"]))


class AnalysisOut(BaseModel):
    """El análisis del que sale el tracklist que se muestra."""

    job_id: int
    engine: str
    precision: Precision
    is_complete: bool                  # si no, el tracklist es lo que se ha encontrado hasta ahora
    percent: int                       # parte del análisis que está hecha
    finished_at: Optional[str]         # None si está en marcha

    @classmethod
    def from_job(cls, job: StoredJob) -> "AnalysisOut":
        return cls(job_id=job.id, engine=job.engine, precision=job.precision, percent=job.percent,
                   is_complete=job.status is JobStatus.COMPLETED, finished_at=job.finished_at)


class SetOut(SetInfoOut):
    id: int
    created_at: str
    job: Optional[JobOut]              # el último, que puede estar en marcha o haber fallado
    analysis: Optional[AnalysisOut]    # None si todavía no hay tracklist
    has_edits: bool
    track_count: int
    identified_percent: Optional[int]
    published_count: int               # canciones del tracklist de la descripción
    entries: list[EntryOut]


class LibraryUpdateOut(Schema):
    files_done: int
    files_total: Optional[int]         # None mientras se recorre la carpeta
    seconds_left: Optional[int]


class LibraryProblemOut(Schema):
    code: str
    message: str


class LibraryOut(Schema):
    folder: Optional[str]              # None si no se ha configurado
    is_available: bool                 # el disco está conectado
    songs: int
    pending: int
    skipped: int
    unreadable: int
    updated_at: Optional[str]
    update: Optional[LibraryUpdateOut]
    problem: Optional[LibraryProblemOut]


class MatchOut(BaseModel):
    entry_id: int
    position: int
    artist: str
    title: str
    version: str


class ArchivedSetOut(Schema):
    id: int
    platform: Platform
    title: str
    channel: str
    thumbnail_url: Optional[str]
    duration: float
    status: JobStatus
    error_message: Optional[str]
    analyzed_at: str
    track_count: int
    identified_percent: Optional[int]
    analyzed_percent: Optional[int]    # None sin tracklist; 100 si es de un análisis completo
    matches: list[MatchOut]

    @classmethod
    def from_archive(cls, item: ArchivedSet) -> "ArchivedSetOut":
        matches = [MatchOut(entry_id=row["id"], position=row["position"], artist=row["artist"], title=row["title"],
                            version=row["version"]) for row in item.matches]
        return cls(**{**vars(item), "matches": matches})


class ArchivePageOut(BaseModel):
    items: list[ArchivedSetOut]
    total: int
    page: int
    page_size: int

    @classmethod
    def from_page(cls, page: ArchivePage) -> "ArchivePageOut":
        return cls(items=[ArchivedSetOut.from_archive(item) for item in page.items], total=page.total,
                   page=page.page, page_size=page.page_size)
