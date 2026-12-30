"""
Correcciones del usuario en un tracklist.

Lo que dijo el motor se queda en `original_json`, para poder restaurarlo.
"""

import json
import sqlite3
from dataclasses import dataclass
from math import floor
from typing import Optional

from src.core.models import Confidence, EntryKind
from src.core.titles import normalize, song_key
from src.web.database import Database
from src.web.errors import ApiError

# Datos de la grabación que reconoció el motor: no valen para otra canción
_RECORDING_FIELDS = ("label", "isrc", "artwork_url", "link")


@dataclass(frozen=True)
class EntryChanges:
    """Lo que no se quiere cambiar queda en None."""

    artist: Optional[str] = None
    title: Optional[str] = None
    version: Optional[str] = None
    position: Optional[int] = None


class TracklistEditor:
    """Quien llama comprueba antes que la sesión no se esté analizando."""

    def __init__(self, database: Database):
        self._database = database

    def get(self, entry_id: int) -> sqlite3.Row:
        row = self._database.query_one("SELECT * FROM entries WHERE id = ?", (entry_id,))
        if row is None:
            raise ApiError(404, "not_found", "No existe esa canción")
        return row

    def add(self, set_id: int, changes: EntryChanges) -> sqlite3.Row:
        song = _checked_song(changes.artist or "", changes.title or "", changes.version or "")
        position = changes.position or 0
        self._check_position(set_id, position)
        with self._database.transaction() as connection:
            entry_id = connection.execute(
                """INSERT INTO entries (set_id, kind, position, end_position, artist, title, version, confidence,
                                        edited, search_text)
                   VALUES (?, 'track', ?, ?, ?, ?, ?, 'sure', 1, ?)""",
                (set_id, position, position, *song, normalize(" ".join(song)))).lastrowid
        return self.get(entry_id)

    def edit(self, entry_id: int, changes: EntryChanges) -> sqlite3.Row:
        """Cambia una canción, o identifica un tramo si se le pone título."""
        entry = self._existing(entry_id)
        before = (entry["artist"], entry["title"], entry["version"])
        after = _checked_song(*(old if new is None else new for old, new in
                                zip(before, (changes.artist, changes.title, changes.version))))
        position = entry["position"] if changes.position is None else changes.position
        self._check_position(entry["set_id"], position)
        if after == before and position == entry["position"]:
            return entry

        values = {
            "kind": EntryKind.TRACK, "artist": after[0], "title": after[1], "version": after[2],
            "position": position, "end_position": max(position, entry["end_position"]),
            "confidence": Confidence.SURE, "edited": 1, "list_status": None, "search_text": normalize(" ".join(after)),
        }
        if song_key(*after) != song_key(*before):
            values |= dict.fromkeys(_RECORDING_FIELDS)
        return self._update(entry_id, values)

    def confirm(self, entry_id: int) -> sqlite3.Row:
        entry = self._existing(entry_id)
        if entry["kind"] != EntryKind.TRACK:
            raise ApiError(422, "not_a_track", "Un tramo sin identificar no se puede confirmar: escribe su título")
        if entry["confidence"] == Confidence.SURE:
            return entry
        return self._update(entry_id, {"confidence": Confidence.SURE, "confirmed": 1})

    def remove(self, entry_id: int) -> None:
        if self._existing(entry_id)["kind"] != EntryKind.TRACK:
            raise ApiError(422, "not_a_track", "Un tramo sin identificar no se puede quitar")
        self._update(entry_id, {"deleted": 1})

    def restore(self, entry_id: int) -> sqlite3.Row:
        """Deshace el borrado o, si no estaba borrada, recupera los datos del motor."""
        entry = self.get(entry_id)
        if entry["deleted"]:
            return self._update(entry_id, {"deleted": 0})
        if entry["original_json"] is None:
            raise ApiError(409, "nothing_to_restore", "Esta canción la has añadido tú: no hay datos que restaurar")
        original = json.loads(entry["original_json"])
        song = (original["artist"], original["title"], original["version"])
        return self._update(entry_id, {**original, "edited": 0, "confirmed": 0,
                                       "search_text": normalize(" ".join(song))})

    def _existing(self, entry_id: int) -> sqlite3.Row:
        entry = self.get(entry_id)
        if entry["deleted"]:
            raise ApiError(409, "entry_removed", "La canción está quitada. Deshazlo antes de cambiarla")
        return entry

    def _update(self, entry_id: int, values: dict) -> sqlite3.Row:
        # Los nombres de columna salen siempre de este archivo o de `original_json`
        columns = ", ".join(f"{column} = ?" for column in values)
        with self._database.transaction() as connection:
            connection.execute(f"UPDATE entries SET {columns} WHERE id = ?", (*values.values(), entry_id))
        return self.get(entry_id)

    def _check_position(self, set_id: int, position: int) -> None:
        duration = self._database.query_one("SELECT duration FROM sets WHERE id = ?", (set_id,))["duration"]
        if not 0 <= position <= floor(duration):
            raise ApiError(422, "invalid_position", "El minuto tiene que estar dentro de la sesión")


def _checked_song(artist: str, title: str, version: str) -> tuple[str, str, str]:
    song = tuple(" ".join(text.split()) for text in (artist, title, version))
    if not song[1]:
        raise ApiError(422, "empty_title", "El título no puede estar vacío")
    return song
