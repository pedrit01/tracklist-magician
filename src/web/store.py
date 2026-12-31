"""
Sesiones, análisis, fragmentos y tracklists guardados en la base de datos.
"""

import json
import sqlite3
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Iterable, Optional

from src.core.models import Clip, Match, TracklistEntry
from src.core.sampling import Precision
from src.core.titles import normalize
from src.sources.downloader import SetInfo
from src.sources.links import Platform
from src.web.database import Database


class JobStatus(StrEnum):
    QUEUED = "queued"
    DOWNLOADING = "downloading"
    RECOGNIZING = "recognizing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

    @property
    def is_final(self) -> bool:
        return self in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED)


@dataclass(frozen=True)
class StoredSet:
    id: int
    info: SetInfo
    active_job_id: Optional[int]
    created_at: str


@dataclass(frozen=True)
class StoredJob:
    id: int
    set_id: int
    engine: str
    precision: Precision
    status: JobStatus
    error_code: Optional[str]
    error_message: Optional[str]
    clips_done: int
    clips_total: int
    created_at: str
    started_at: Optional[str]
    finished_at: Optional[str]


class Store:
    def __init__(self, database: Database):
        self._database = database

    # --- Sesiones --------------------------------------------------------------------

    def add_set(self, info: SetInfo) -> StoredSet:
        with self._database.transaction() as connection:
            set_id = connection.execute(
                """INSERT INTO sets (platform, external_id, url, title, channel, thumbnail_url, duration,
                                     created_at, search_text, description)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (info.platform, info.external_id, info.url, info.title, info.channel, info.thumbnail_url,
                 info.duration, _now(), normalize(f"{info.title} {info.channel}"), info.description)).lastrowid
        return self.get_set(set_id)

    def get_set(self, set_id: int) -> Optional[StoredSet]:
        return _read_set(self._database.query_one("SELECT * FROM sets WHERE id = ?", (set_id,)))

    def find_set(self, platform: Platform, external_id: str) -> Optional[StoredSet]:
        return _read_set(self._database.query_one(
            "SELECT * FROM sets WHERE platform = ? AND external_id = ?", (platform, external_id)))

    def save_description(self, set_id: int, description: str) -> None:
        with self._database.transaction() as connection:
            connection.execute("UPDATE sets SET description = ? WHERE id = ?", (description, set_id))

    def has_edits(self, set_id: int) -> bool:
        """El usuario ha corregido, confirmado, añadido o quitado algo del tracklist."""
        # Una canción que añadió y luego quitó no deja nada que perder
        return self._database.query_one(
            """SELECT 1 FROM entries WHERE set_id = ? AND (edited OR confirmed OR deleted)
                                       AND NOT (deleted AND original_json IS NULL) LIMIT 1""",
            (set_id,)) is not None

    # --- Análisis ----------------------------------------------------------------------

    def add_job(self, set_id: int, engine: str, precision: Precision) -> StoredJob:
        """Pone en cola un análisis nuevo.

        Los anteriores que no llegaron a dar un tracklist ya no sirven y se borran.
        """
        with self._database.transaction() as connection:
            connection.execute(
                "DELETE FROM jobs WHERE set_id = ? AND status IN ('failed', 'cancelled')", (set_id,))
            job_id = connection.execute(
                """INSERT INTO jobs (set_id, engine, precision, status, queue_order, created_at)
                   VALUES (?, ?, ?, 'queued', (SELECT COALESCE(MAX(queue_order), 0) + 1 FROM jobs), ?)""",
                (set_id, engine, precision, _now())).lastrowid
        return self.get_job(job_id)

    def requeue_job(self, job_id: int) -> StoredJob:
        """Vuelve a poner un análisis al final de la cola, con lo que ya había reconocido."""
        with self._database.transaction() as connection:
            connection.execute("DELETE FROM clips WHERE job_id = ? AND result = 'error'", (job_id,))
            connection.execute(
                """UPDATE jobs SET status = 'queued', error_code = NULL, error_message = NULL,
                                   started_at = NULL, finished_at = NULL,
                                   queue_order = (SELECT MAX(queue_order) + 1 FROM jobs)
                   WHERE id = ?""", (job_id,))
        return self.get_job(job_id)

    def get_job(self, job_id: int) -> Optional[StoredJob]:
        return _read_job(self._database.query_one(f"{_SELECT_JOB} WHERE id = ?", (job_id,)))

    def latest_job(self, set_id: int) -> Optional[StoredJob]:
        return _read_job(self._database.query_one(
            f"{_SELECT_JOB} WHERE set_id = ? ORDER BY id DESC LIMIT 1", (set_id,)))

    def next_queued_job(self) -> Optional[StoredJob]:
        return _read_job(self._database.query_one(
            f"{_SELECT_JOB} WHERE status = 'queued' ORDER BY queue_order LIMIT 1"))

    def queue_position(self, job_id: int) -> Optional[int]:
        """Lugar en la cola, desde 1. None si no está esperando."""
        row = self._database.query_one(
            """SELECT (SELECT COUNT(*) FROM jobs AS other
                       WHERE other.status = 'queued' AND other.queue_order <= jobs.queue_order) AS position
               FROM jobs WHERE id = ? AND status = 'queued'""", (job_id,))
        return row["position"] if row else None

    def start_download(self, job_id: int) -> None:
        with self._database.transaction() as connection:
            connection.execute("UPDATE jobs SET status = 'downloading', started_at = ? WHERE id = ?",
                               (_now(), job_id))

    def start_recognition(self, job_id: int) -> None:
        with self._database.transaction() as connection:
            connection.execute("UPDATE jobs SET status = 'recognizing' WHERE id = ?", (job_id,))

    def set_clips_total(self, job_id: int, total: int) -> None:
        with self._database.transaction() as connection:
            connection.execute("UPDATE jobs SET clips_total = ? WHERE id = ?", (total, job_id))

    def stop_job(self, job_id: int, status: JobStatus, code: Optional[str] = None,
                 message: Optional[str] = None) -> None:
        """Termina un análisis sin tracklist. No cambia uno que ya había terminado."""
        with self._database.transaction() as connection:
            connection.execute(
                f"""UPDATE jobs SET status = ?, error_code = ?, error_message = ?, finished_at = ?
                    WHERE id = ? AND {_IS_OPEN}""", (status, code, message, _now(), job_id))

    def complete_job(self, job_id: int, entries: Iterable[TracklistEntry]) -> None:
        """Guarda el tracklist y sustituye al anterior, todo a la vez."""
        with self._database.transaction() as connection:
            set_id = connection.execute("SELECT set_id FROM jobs WHERE id = ?", (job_id,)).fetchone()["set_id"]
            connection.execute("DELETE FROM entries WHERE set_id = ?", (set_id,))
            connection.executemany(
                """INSERT INTO entries (set_id, kind, position, end_position, artist, title, version, confidence,
                                        detections, label, isrc, artwork_url, link, library_path, list_status,
                                        original_json, search_text)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [_entry_values(set_id, entry) for entry in entries])
            connection.execute("UPDATE jobs SET status = 'completed', finished_at = ? WHERE id = ?",
                               (_now(), job_id))
            connection.execute("UPDATE sets SET active_job_id = ? WHERE id = ?", (job_id, set_id))
            connection.execute("DELETE FROM jobs WHERE set_id = ? AND id <> ?", (set_id, job_id))

    def fail_interrupted_jobs(self) -> None:
        """Al arrancar no puede haber nada en curso: lo que lo parezca se quedó a medias."""
        with self._database.transaction() as connection:
            connection.execute(
                """UPDATE jobs SET status = 'failed', error_code = 'interrupted', error_message = ?,
                                   finished_at = ?
                   WHERE status IN ('downloading', 'recognizing')""",
                ("La aplicación se cerró durante el análisis. Reinténtalo para continuar", _now()))

    # --- Fragmentos -------------------------------------------------------------------------

    def save_clip(self, job_id: int, clip: Clip) -> None:
        match_json = json.dumps(asdict(clip.match), ensure_ascii=False) if clip.match else None
        self._write_clip(job_id, clip.position, "match" if clip.match else "none", match_json)

    def save_failed_clip(self, job_id: int, position: int) -> None:
        self._write_clip(job_id, position, "error", None)

    def answered_clips(self, job_id: int) -> dict[int, Clip]:
        """Fragmentos ya consultados, por su posición. Los fallidos no cuentan."""
        rows = self._database.query(
            "SELECT position, match_json FROM clips WHERE job_id = ? AND result <> 'error' ORDER BY position",
            (job_id,))
        return {row["position"]: Clip(row["position"],
                                      Match(**json.loads(row["match_json"])) if row["match_json"] else None)
                for row in rows}

    def _write_clip(self, job_id: int, position: int, result: str, match_json: Optional[str]) -> None:
        with self._database.transaction() as connection:
            connection.execute("INSERT OR REPLACE INTO clips (job_id, position, result, match_json) VALUES (?, ?, ?, ?)",
                               (job_id, position, result, match_json))

    # --- Tracklist -----------------------------------------------------------------------------

    def list_entries(self, set_id: int) -> list[sqlite3.Row]:
        return self._database.query(
            "SELECT * FROM entries WHERE set_id = ? AND NOT deleted ORDER BY position, id", (set_id,))


_SELECT_JOB = "SELECT *, (SELECT COUNT(*) FROM clips WHERE job_id = jobs.id) AS clips_done FROM jobs"
_IS_OPEN = "status IN ('queued', 'downloading', 'recognizing')"


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _read_set(row: Optional[sqlite3.Row]) -> Optional[StoredSet]:
    if row is None:
        return None
    info = SetInfo(platform=Platform(row["platform"]), external_id=row["external_id"], url=row["url"],
                   title=row["title"], channel=row["channel"], duration=row["duration"],
                   thumbnail_url=row["thumbnail_url"], description=row["description"])
    return StoredSet(id=row["id"], info=info, active_job_id=row["active_job_id"], created_at=row["created_at"])


def _read_job(row: Optional[sqlite3.Row]) -> Optional[StoredJob]:
    if row is None:
        return None
    return StoredJob(id=row["id"], set_id=row["set_id"], engine=row["engine"], precision=Precision(row["precision"]),
                     status=JobStatus(row["status"]), error_code=row["error_code"],
                     error_message=row["error_message"], clips_done=row["clips_done"],
                     clips_total=row["clips_total"], created_at=row["created_at"], started_at=row["started_at"],
                     finished_at=row["finished_at"])


def _entry_values(set_id: int, entry: TracklistEntry) -> tuple:
    match = entry.match or Match(artist="", title="")
    # Sin el archivo de la biblioteca: corregir el nombre no lo cambia, así que no hay que restaurarlo
    original = {"kind": entry.kind, "position": entry.position, "end_position": entry.end, "artist": match.artist,
                "title": entry.title, "version": entry.version, "confidence": entry.confidence, "label": match.label,
                "isrc": match.isrc, "artwork_url": match.artwork_url, "link": match.link,
                "list_status": entry.list_status}
    return (set_id, entry.kind, entry.position, entry.end, match.artist, entry.title, entry.version,
            entry.confidence, entry.detections, match.label, match.isrc, match.artwork_url, match.link,
            match.library_path, entry.list_status, json.dumps(original, ensure_ascii=False),
            normalize(f"{match.artist} {entry.title} {entry.version}"))
