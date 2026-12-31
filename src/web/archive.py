"""
Archivo de sesiones: listado con búsqueda, filtros y orden, y borrado.
"""

import sqlite3
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Optional

from src.core.titles import normalize
from src.sources.links import Platform
from src.web.database import Database
from src.web.errors import ApiError
from src.web.store import JobStatus, done_percent

PAGE_SIZE = 25


class SortField(StrEnum):
    DATE = "date"
    TITLE = "title"
    DURATION = "duration"


class SortOrder(StrEnum):
    ASC = "asc"
    DESC = "desc"


@dataclass(frozen=True)
class ArchiveQuery:
    text: str = ""
    platform: Optional[Platform] = None
    status: Optional[JobStatus] = None
    sort: SortField = SortField.DATE
    order: SortOrder = SortOrder.DESC
    page: int = 1


@dataclass(frozen=True)
class ArchivedSet:
    id: int
    platform: Platform
    title: str
    channel: str
    thumbnail_url: Optional[str]
    duration: float
    status: JobStatus
    # Por qué falló el último análisis
    error_message: Optional[str]
    analyzed_at: str
    track_count: int
    # None si todavía no tiene tracklist
    identified_percent: Optional[int]
    # Parte de la sesión que abarca el tracklist. Menos de 100 si el análisis no terminó
    analyzed_percent: Optional[int]
    # Canciones que coinciden con la búsqueda
    matches: list[sqlite3.Row] = field(default_factory=list)


@dataclass(frozen=True)
class ArchivePage:
    items: list[ArchivedSet]
    total: int
    page: int
    page_size: int


# Una sesión se muestra con el estado de su último análisis, pero con la fecha y
# las canciones del que dio el tracklist
_FROM_SETS = """
    FROM sets
    JOIN jobs AS latest ON latest.id = (SELECT MAX(id) FROM jobs WHERE set_id = sets.id)
    LEFT JOIN jobs AS active ON active.id = sets.active_job_id
"""
_SORT_COLUMNS = {
    SortField.DATE: "analyzed_at",
    SortField.TITLE: "sets.search_text",    # normalizado: "Ángel" va con la A
    SortField.DURATION: "sets.duration",
}


class Archive:
    def __init__(self, database: Database):
        self._database = database

    def search(self, query: ArchiveQuery) -> ArchivePage:
        words = normalize(query.text).split()
        if query.text.strip() and not words:
            # Solo signos: no hay ninguna palabra que buscar
            return ArchivePage([], 0, query.page, PAGE_SIZE)

        condition, parameters = _filters(query, words)
        total = self._database.query_one(f"SELECT COUNT(*) AS total {_FROM_SETS} WHERE {condition}",
                                         parameters)["total"]
        rows = self._database.query(
            f"""SELECT sets.*, latest.status, latest.error_message,
                       COALESCE(active.finished_at, latest.created_at) AS analyzed_at,
                       active.status AS active_status, active.clips_total,
                       (SELECT COUNT(*) FROM clips WHERE job_id = active.id) AS clips_done,
                       (SELECT COUNT(*) FROM entries
                        WHERE set_id = sets.id AND kind = 'track' AND NOT deleted) AS track_count,
                       (SELECT COALESCE(SUM(end_position - position), 0) FROM entries
                        WHERE set_id = sets.id AND kind = 'unidentified' AND NOT deleted) AS unidentified
                {_FROM_SETS} WHERE {condition}
                ORDER BY {_SORT_COLUMNS[query.sort]} {query.order.upper()}, sets.id DESC
                LIMIT ? OFFSET ?""",
            (*parameters, PAGE_SIZE, (query.page - 1) * PAGE_SIZE))
        return ArchivePage([self._read(row, words) for row in rows], total, query.page, PAGE_SIZE)

    def delete(self, set_id: int) -> None:
        """Borra la sesión con sus análisis, sus fragmentos y su tracklist.

        Quien llama comprueba antes que no se esté analizando.
        """
        with self._database.transaction() as connection:
            if connection.execute("DELETE FROM sets WHERE id = ?", (set_id,)).rowcount == 0:
                raise ApiError(404, "not_found", "No existe esa sesión")

    def _read(self, row: sqlite3.Row, words: list[str]) -> ArchivedSet:
        identified = analyzed = None
        if row["active_job_id"] is not None:
            identified = identified_percent(row["duration"], row["unidentified"])
            analyzed = done_percent(JobStatus(row["active_status"]), row["clips_done"], row["clips_total"])
        return ArchivedSet(id=row["id"], platform=Platform(row["platform"]), title=row["title"],
                           channel=row["channel"], thumbnail_url=row["thumbnail_url"], duration=row["duration"],
                           status=JobStatus(row["status"]), error_message=row["error_message"],
                           analyzed_at=row["analyzed_at"], track_count=row["track_count"],
                           identified_percent=identified, analyzed_percent=analyzed,
                           matches=self._matching_entries(row["id"], words) if words else [])

    def _matching_entries(self, set_id: int, words: list[str]) -> list[sqlite3.Row]:
        condition, parameters = _entry_condition(words)
        return self._database.query(
            f"""SELECT entries.* FROM entries JOIN sets ON sets.id = entries.set_id
                WHERE entries.set_id = ? AND {condition} ORDER BY entries.position, entries.id""",
            (set_id, *parameters))


def identified_percent(duration: float, unidentified_seconds: float) -> int:
    """Parte de la sesión que no está en tramos sin identificar."""
    if duration <= 0:
        return 0
    return max(0, min(100, round(100 * (1 - unidentified_seconds / duration))))


def _filters(query: ArchiveQuery, words: list[str]) -> tuple[str, list[str]]:
    conditions, parameters = ["1 = 1"], []
    if query.platform:
        conditions.append("sets.platform = ?")
        parameters.append(query.platform)
    if query.status:
        conditions.append("latest.status = ?")
        parameters.append(query.status)
    if words:
        in_set = " AND ".join(["sets.search_text LIKE ?"] * len(words))
        in_entry, entry_parameters = _entry_condition(words)
        conditions.append(f"(({in_set}) OR EXISTS (SELECT 1 FROM entries WHERE set_id = sets.id AND {in_entry}))")
        parameters += [*_patterns(words), *entry_parameters]
    return " AND ".join(conditions), parameters


def _entry_condition(words: list[str]) -> tuple[str, list[str]]:
    """Canciones que contienen alguna palabra y, junto con su sesión, todas.

    Así "thunderdome angerfist" encuentra a Angerfist dentro de Thunderdome.
    """
    any_word = " OR ".join(["entries.search_text LIKE ?"] * len(words))
    all_words = " AND ".join(["(sets.search_text || ' ' || entries.search_text) LIKE ?"] * len(words))
    return f"(NOT entries.deleted AND ({any_word}) AND {all_words})", _patterns(words) * 2


def _patterns(words: list[str]) -> list[str]:
    # Las palabras normalizadas solo tienen letras y números: no hay comodines que escapar
    return [f"%{word}%" for word in words]
