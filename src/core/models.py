"""
Datos que comparten los motores, la unión de detecciones y la exportación.

Las posiciones y duraciones son segundos desde el principio de la sesión.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Optional


@dataclass(frozen=True)
class Match:
    """Canción que ha devuelto un motor, tal como la escribe él, o un archivo de la biblioteca."""

    artist: str
    title: str                       # puede llevar la versión: "Heroes (DJ Juanma Remix)"
    track_id: Optional[str] = None   # identificador de la canción en el motor
    label: Optional[str] = None
    isrc: Optional[str] = None
    artwork_url: Optional[str] = None
    link: Optional[str] = None
    # Solo si se ha reconocido con la biblioteca: su archivo, desde la carpeta de música
    library_path: Optional[str] = None


@dataclass(frozen=True)
class Clip:
    """Fragmento ya consultado. Sin `match`, no se ha reconocido."""

    position: int
    match: Optional[Match] = None


class EntryKind(StrEnum):
    TRACK = "track"
    UNIDENTIFIED = "unidentified"


class Confidence(StrEnum):
    SURE = "sure"
    DOUBTFUL = "doubtful"


class ListStatus(StrEnum):
    """Relación de una canción con el tracklist que publica el autor."""

    LISTED = "listed"
    UNLISTED = "unlisted"
    PROPOSED = "proposed"                # está en la lista, pero el motor no la ha reconocido
    PROPOSED_NEARBY = "proposed_nearby"  # igual, y además su minuto es aproximado


@dataclass(frozen=True)
class TracklistEntry:
    """Una canción o un tramo sin identificar."""

    kind: EntryKind
    position: int
    end: int
    # Solo en las canciones
    title: str = ""                  # sin la versión
    version: str = ""
    detections: int = 0
    confidence: Optional[Confidence] = None
    match: Optional[Match] = None
    # Sin lista del autor, o si no encaja, queda en None
    list_status: Optional[ListStatus] = None
    # Solo en los tramos: False si no se ha llegado a preguntar por él
    analyzed: bool = True
