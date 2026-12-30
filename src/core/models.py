"""
Datos que comparten los motores, la unión de detecciones y la exportación.

Las posiciones y duraciones son segundos desde el principio de la sesión.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Optional


@dataclass(frozen=True)
class Match:
    """Canción que ha devuelto un motor, tal como la escribe él."""

    artist: str
    title: str                       # puede llevar la versión: "Heroes (DJ Juanma Remix)"
    track_id: Optional[str] = None   # identificador de la canción en el motor
    label: Optional[str] = None
    isrc: Optional[str] = None
    artwork_url: Optional[str] = None
    link: Optional[str] = None


@dataclass(frozen=True)
class Clip:
    """Fragmento ya consultado. Sin `match`, el motor no lo ha reconocido."""

    position: int
    match: Optional[Match] = None


class EntryKind(StrEnum):
    TRACK = "track"
    UNIDENTIFIED = "unidentified"


class Confidence(StrEnum):
    SURE = "sure"
    DOUBTFUL = "doubtful"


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
