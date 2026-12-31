"""
Exportación del tracklist: CSV y XLSX para fake-music-hunter (FMH) y texto.

FMH reconoce las columnas por su nombre y toma el nombre de la lista de la
primera fila del XLSX o del nombre del CSV.
"""

import csv
import io
import re
from dataclasses import dataclass
from typing import Iterable, Optional

from openpyxl import Workbook
from openpyxl.styles import Font

from src.core.models import Confidence, EntryKind
from src.core.times import format_time

COLUMNS = ("N.º", "Artista", "Título", "Versión", "Minuto", "Confianza", "Sello", "ISRC", "Sesión", "Enlace")
_COLUMN_WIDTHS = (6, 30, 40, 28, 10, 11, 24, 16, 40, 50)
_CONFIDENCE_NAMES = {Confidence.SURE: "Segura", Confidence.DOUBTFUL: "Dudosa"}
UNIDENTIFIED_TEXT = "ID - ID"

# Con estos comienzos, una hoja de cálculo toma el texto por una fórmula
_FORMULA_STARTS = ("=", "+", "-", "@")

_CONTROL_CHARACTERS = re.compile(r"[\x00-\x1f\x7f-\x9f\ufffe\uffff]+")
_FORBIDDEN_IN_FILE_NAMES = re.compile(r'[<>:"|?*]+')
_SLASHES = re.compile(r"[/\\]+")
_WINDOWS_RESERVED_NAMES = re.compile(r"(?:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?", re.IGNORECASE)
# El límite habitual es de 255 bytes, y falta la extensión
_MAX_FILE_NAME_BYTES = 200


@dataclass(frozen=True)
class ExportEntry:
    kind: EntryKind
    position: int
    set_url: str                # la sesión, en este minuto si se puede
    artist: str = ""
    title: str = ""
    version: str = ""
    confidence: Optional[Confidence] = None
    label: Optional[str] = None
    isrc: Optional[str] = None


def to_csv(set_title: str, entries: Iterable[ExportEntry]) -> bytes:
    """Separado por punto y coma y con BOM, para que Excel en español lo abra bien."""
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";", lineterminator="\r\n")
    writer.writerow(COLUMNS)
    for row in _rows(set_title, entries):
        writer.writerow([_escape_formula(cell) if isinstance(cell, str) else cell for cell in row])
    return output.getvalue().encode("utf-8-sig")


def to_xlsx(set_title: str, entries: Iterable[ExportEntry]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Tracklist"
    # FMH se queda con lo que hay antes de " / "
    _write_row(sheet, 1, [re.sub(r"\s/(?=\s)", " -", _clean(set_title))])
    _write_row(sheet, 2, COLUMNS)
    for number, row in enumerate(_rows(set_title, entries), start=3):
        _write_row(sheet, number, row)

    for cell in (*sheet[1], *sheet[2]):
        cell.font = Font(bold=True)
    for column, width in zip(sheet.columns, _COLUMN_WIDTHS):
        sheet.column_dimensions[column[1].column_letter].width = width
    sheet.freeze_panes = "A3"
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def to_text(entries: Iterable[ExportEntry]) -> str:
    """Una línea por entrada: "04:30 Bossma 7 - Heroes (DJ Juanma Remix)"."""
    return "".join(f"{format_time(entry.position)} {_song_text(entry)}\n" for entry in entries)


def file_name(set_title: str, extension: str) -> str:
    """Nombre de archivo válido en macOS y Windows."""
    name = _SLASHES.sub("-", _clean(set_title))
    name = _clean(_FORBIDDEN_IN_FILE_NAMES.sub(" ", name))
    name = name.encode()[:_MAX_FILE_NAME_BYTES].decode(errors="ignore").strip(" .")
    if not name.strip("-") or _WINDOWS_RESERVED_NAMES.fullmatch(name):
        name = f"tracklist {name}".strip(" -")
    return f"{name}.{extension}"


def _rows(set_title: str, entries: Iterable[ExportEntry]) -> list[tuple]:
    tracks = [entry for entry in entries if entry.kind is EntryKind.TRACK]
    return [(number, _clean(track.artist), _clean(track.title), _clean(track.version), format_time(track.position),
             _CONFIDENCE_NAMES.get(track.confidence, ""), _clean(track.label), _clean(track.isrc),
             _clean(set_title), track.set_url)
            for number, track in enumerate(tracks, start=1)]


def _write_row(sheet, number: int, values: Iterable) -> None:
    for column, value in enumerate(values, start=1):
        cell = sheet.cell(number, column, value)
        if isinstance(value, str):
            cell.data_type = "s"    # openpyxl convierte en fórmula lo que empieza por "="


def _song_text(entry: ExportEntry) -> str:
    if entry.kind is EntryKind.UNIDENTIFIED:
        return UNIDENTIFIED_TEXT
    artist, title, version = _clean(entry.artist), _clean(entry.title), _clean(entry.version)
    song = f"{artist} - {title}" if artist else title
    return f"{song} ({version})" if version else song


def _escape_formula(text: str) -> str:
    return f"'{text}" if text.startswith(_FORMULA_STARTS) else text


def _clean(text: Optional[str]) -> str:
    """Una sola línea, sin caracteres de control, que XLSX no admite."""
    return " ".join(_CONTROL_CHARACTERS.sub(" ", text or "").split())
