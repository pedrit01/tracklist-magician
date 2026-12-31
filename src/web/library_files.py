"""
Archivos de la biblioteca guardados en la base de datos, y en qué estado está cada uno.
"""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import PurePosixPath
from typing import Collection, Iterable, Mapping, Optional, Sequence

from src.core.file_names import read_song_name
from src.core.models import Match
from src.library.files import AudioDetails, AudioFile
from src.web.database import Database


class FileStatus(StrEnum):
    PENDING = "pending"
    INDEXED = "indexed"
    SKIPPED = "skipped"            # es una muestra o una mezcla
    UNREADABLE = "unreadable"


@dataclass(frozen=True)
class Changes:
    """Lo que hay que hacer para que el índice coincida con la carpeta de música."""

    removed: Sequence[int]         # números de los que ya no están
    added: Sequence[AudioFile]


class LibraryFiles:
    """El número de cada archivo es también el de la canción en el índice."""

    def __init__(self, database: Database):
        self._database = database

    # --- Qué hay --------------------------------------------------------------------------

    def compare(self, found: Collection[AudioFile]) -> Changes:
        """Un archivo que ha cambiado se quita y se añade: su contenido puede ser otro."""
        known = {AudioFile(row["path"], row["size"], row["modified"]): row["id"]
                 for row in self._database.query("SELECT id, path, size, modified FROM library_files")}
        current = set(found)
        return Changes(removed=[file_id for file, file_id in known.items() if file not in current],
                       added=[file for file in found if file not in known])

    def apply(self, changes: Changes) -> None:
        with self._database.transaction() as connection:
            connection.executemany("DELETE FROM library_files WHERE id = ?",
                                   [(file_id,) for file_id in changes.removed])
            connection.executemany("INSERT INTO library_files (path, size, modified) VALUES (?, ?, ?)",
                                   [(file.path, file.size, file.modified) for file in changes.added])

    def counts(self) -> dict[FileStatus, int]:
        rows = self._database.query("SELECT status, COUNT(*) AS files FROM library_files GROUP BY status")
        return dict.fromkeys(FileStatus, 0) | {FileStatus(row["status"]): row["files"] for row in rows}

    def pending(self, after: int, limit: int) -> dict[int, str]:
        """Los siguientes por indexar: su número y su ruta."""
        rows = self._database.query(
            "SELECT id, path FROM library_files WHERE status = 'pending' AND id > ? ORDER BY id LIMIT ?", (after, limit))
        return {row["id"]: row["path"] for row in rows}

    def unreadable_paths(self) -> list[str]:
        rows = self._database.query("SELECT path FROM library_files WHERE status = 'unreadable' ORDER BY path")
        return [row["path"] for row in rows]

    def songs(self, file_ids: Iterable[int]) -> dict[int, Match]:
        """Canciones indexadas con estos números."""
        rows = self._database.query(
            """SELECT id, path, artist_tag, title_tag FROM library_files
               WHERE status = 'indexed' AND id IN (SELECT value FROM json_each(?))""", (json.dumps(list(file_ids)),))
        return {row["id"]: _song(row["path"], row["artist_tag"], row["title_tag"]) for row in rows}

    # --- Indexar --------------------------------------------------------------------------

    def save_tags(self, details: Mapping[int, AudioDetails]) -> None:
        with self._database.transaction() as connection:
            connection.executemany("UPDATE library_files SET artist_tag = ?, title_tag = ? WHERE id = ?",
                                   [(item.artist, item.title, file_id) for file_id, item in details.items()])

    def set_status(self, file_ids: Iterable[int], status: FileStatus) -> None:
        with self._database.transaction() as connection:
            connection.executemany("UPDATE library_files SET status = ? WHERE id = ?",
                                   [(status, file_id) for file_id in file_ids])

    def forget_index(self) -> None:
        """El índice se ha perdido: hay que volver a crearlo."""
        with self._database.transaction() as connection:
            connection.execute("UPDATE library_files SET status = 'pending' WHERE status = 'indexed'")

    # --- Última actualización completa ------------------------------------------------------

    @property
    def updated_at(self) -> Optional[str]:
        row = self._database.query_one("SELECT finished_at FROM library_updates")
        return row["finished_at"] if row else None

    def save_update(self) -> None:
        with self._database.transaction() as connection:
            connection.execute("DELETE FROM library_updates")
            connection.execute("INSERT INTO library_updates (finished_at) VALUES (?)",
                               (datetime.now(UTC).isoformat(timespec="seconds"),))


def _song(path: str, artist_tag: str, title_tag: str) -> Match:
    artist, title = read_song_name(PurePosixPath(path).name, artist_tag, title_tag)
    return Match(artist=artist, title=title, library_path=path)
