"""
Descarga del tracklist.
"""

import sqlite3
from enum import StrEnum
from urllib.parse import quote

from fastapi import APIRouter, Response

from src.core.exporters import ExportEntry, file_name, to_csv, to_text, to_xlsx
from src.core.models import Confidence, EntryKind
from src.sources.downloader import SetInfo
from src.sources.links import link_at
from src.web.errors import ApiError
from src.web.services import AppServices

router = APIRouter(prefix="/api/sets", tags=["exportación"])


class ExportFormat(StrEnum):
    CSV = "csv"
    XLSX = "xlsx"
    TXT = "txt"


_MEDIA_TYPES = {
    ExportFormat.CSV: "text/csv; charset=utf-8",
    ExportFormat.XLSX: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ExportFormat.TXT: "text/plain; charset=utf-8",
}


@router.get("/{set_id}/export", response_class=Response)
async def export_set(set_id: int, format: ExportFormat, services: AppServices,
                     include_doubtful: bool = True) -> Response:
    """Descarga el tracklist en CSV, XLSX o texto."""
    stored = services.existing_set(set_id)
    if stored.active_job_id is None:
        raise ApiError(409, "no_tracklist", "La sesión todavía no tiene un tracklist que exportar")
    entries = [_export_entry(row, stored.info) for row in services.store.list_entries(set_id)]
    if not include_doubtful:
        entries = [entry for entry in entries if entry.confidence is not Confidence.DOUBTFUL]
    if not any(entry.kind is EntryKind.TRACK for entry in entries):
        raise ApiError(409, "nothing_to_export", "No hay ninguna canción que exportar")

    title = stored.info.title
    if format is ExportFormat.CSV:
        content = to_csv(title, entries)
    elif format is ExportFormat.XLSX:
        content = to_xlsx(title, entries)
    else:
        content = to_text(entries).encode()
    return Response(content, media_type=_MEDIA_TYPES[format],
                    headers={"Content-Disposition": _attachment(file_name(title, format))})


def _export_entry(row: sqlite3.Row, info: SetInfo) -> ExportEntry:
    return ExportEntry(
        kind=EntryKind(row["kind"]), position=row["position"], set_url=link_at(info.platform, info.url, row["position"]),
        artist=row["artist"], title=row["title"], version=row["version"],
        confidence=Confidence(row["confidence"]) if row["confidence"] else None, label=row["label"], isrc=row["isrc"])


def _attachment(name: str) -> str:
    # Las cabeceras solo admiten ASCII: `filename*` lleva el nombre con sus tildes
    return f"attachment; filename*=UTF-8''{quote(name, safe='')}"
