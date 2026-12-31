"""
Base de datos SQLite: apertura, esquema y transacciones.
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Sequence

# Cada elemento lleva la base a la versión siguiente. Una migración publicada
# no se cambia: se añade otra al final.
MIGRATIONS: tuple[str, ...] = (
    """
    CREATE TABLE sets (
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        platform       TEXT NOT NULL,
        external_id    TEXT NOT NULL,
        url            TEXT NOT NULL,
        title          TEXT NOT NULL,
        channel        TEXT NOT NULL,
        thumbnail_url  TEXT,
        duration       REAL NOT NULL,
        -- Análisis del que sale el tracklist que se muestra, que puede estar sin terminar
        active_job_id  INTEGER REFERENCES jobs(id) ON DELETE SET NULL,
        created_at     TEXT NOT NULL,
        search_text    TEXT NOT NULL,
        UNIQUE (platform, external_id)
    );

    CREATE TABLE jobs (
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        set_id         INTEGER NOT NULL REFERENCES sets(id) ON DELETE CASCADE,
        engine         TEXT NOT NULL,
        precision      TEXT NOT NULL,
        status         TEXT NOT NULL CHECK (status IN
                           ('queued', 'downloading', 'recognizing', 'completed', 'failed', 'cancelled')),
        queue_order    INTEGER NOT NULL,
        error_code     TEXT,
        error_message  TEXT,
        clips_total    INTEGER NOT NULL DEFAULT 0,
        created_at     TEXT NOT NULL,
        started_at     TEXT,
        finished_at    TEXT
    );
    -- Una sesión solo puede tener un análisis pendiente o en curso
    CREATE UNIQUE INDEX one_open_job ON jobs(set_id)
        WHERE status IN ('queued', 'downloading', 'recognizing');

    CREATE TABLE clips (
        job_id         INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
        position       INTEGER NOT NULL,
        result         TEXT NOT NULL CHECK (result IN ('match', 'none', 'error')),
        match_json     TEXT,
        PRIMARY KEY (job_id, position)
    ) WITHOUT ROWID;

    CREATE TABLE entries (
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        set_id         INTEGER NOT NULL REFERENCES sets(id) ON DELETE CASCADE,
        kind           TEXT NOT NULL CHECK (kind IN ('track', 'unidentified')),
        position       INTEGER NOT NULL,
        end_position   INTEGER NOT NULL,
        artist         TEXT NOT NULL DEFAULT '',
        title          TEXT NOT NULL DEFAULT '',
        version        TEXT NOT NULL DEFAULT '',
        confidence     TEXT CHECK (confidence IN ('sure', 'doubtful')),
        detections     INTEGER NOT NULL DEFAULT 0,
        label          TEXT,
        isrc           TEXT,
        artwork_url    TEXT,
        link           TEXT,
        -- Lo que dijo el motor, para restaurarlo; NULL si la añadió el usuario
        original_json  TEXT,
        edited         INTEGER NOT NULL DEFAULT 0,
        confirmed      INTEGER NOT NULL DEFAULT 0,
        deleted        INTEGER NOT NULL DEFAULT 0,
        search_text    TEXT NOT NULL
    );
    CREATE INDEX entries_by_set ON entries(set_id, position);
    """,
    """
    -- NULL: no se ha consultado. Vacía: la sesión no tiene
    ALTER TABLE sets ADD COLUMN description TEXT;
    -- Relación con el tracklist del autor. NULL: no hay lista o no encaja
    ALTER TABLE entries ADD COLUMN list_status TEXT
        CHECK (list_status IN ('listed', 'unlisted', 'proposed', 'proposed_nearby'));
    """,
    """
    CREATE TABLE library_files (
        -- También es el número de la canción en el índice, así que no se reutiliza
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        path           TEXT NOT NULL UNIQUE,    -- desde la carpeta de música
        size           INTEGER NOT NULL,
        modified       INTEGER NOT NULL,        -- segundos
        -- Tal como están en el archivo: el nombre de la canción se saca al reconocerla
        artist_tag     TEXT NOT NULL DEFAULT '',
        title_tag      TEXT NOT NULL DEFAULT '',
        status         TEXT NOT NULL DEFAULT 'pending'
                           CHECK (status IN ('pending', 'indexed', 'skipped', 'unreadable'))
    );
    -- Actualizaciones de la biblioteca que han terminado. Solo se guarda la última
    CREATE TABLE library_updates (
        finished_at    TEXT NOT NULL
    );
    -- Archivo de la biblioteca con el que se ha reconocido la canción
    ALTER TABLE entries ADD COLUMN library_path TEXT;
    """,
    """
    -- 0: tramo por el que no se ha llegado a preguntar
    ALTER TABLE entries ADD COLUMN analyzed INTEGER NOT NULL DEFAULT 1;
    """,
)


class Database:
    """Una sola conexión. Las consultas son cortas y las hace siempre el bucle
    de asyncio, así que no hacen falta bloqueos."""

    def __init__(self, path: Path, migrations: Sequence[str] = MIGRATIONS):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(path, isolation_level=None)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA journal_mode = WAL")
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._migrate(migrations)

    def query(self, sql: str, parameters: Sequence = ()) -> list[sqlite3.Row]:
        return self._connection.execute(sql, parameters).fetchall()

    def query_one(self, sql: str, parameters: Sequence = ()) -> sqlite3.Row | None:
        return self._connection.execute(sql, parameters).fetchone()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Todos los cambios del bloque se guardan juntos o no se guarda ninguno."""
        self._connection.execute("BEGIN IMMEDIATE")
        try:
            yield self._connection
        except BaseException:
            self._connection.execute("ROLLBACK")
            raise
        self._connection.execute("COMMIT")

    def close(self) -> None:
        self._connection.close()

    def _migrate(self, migrations: Sequence[str]) -> None:
        current = self._connection.execute("PRAGMA user_version").fetchone()[0]
        if current > len(migrations):
            raise RuntimeError("La base de datos es de una versión más nueva de la aplicación. Actualízala")
        for version, script in enumerate(migrations[current:], start=current + 1):
            try:
                self._connection.executescript(f"BEGIN; {script}; PRAGMA user_version = {version}; COMMIT;")
            except sqlite3.Error:
                if self._connection.in_transaction:
                    self._connection.execute("ROLLBACK")
                raise
