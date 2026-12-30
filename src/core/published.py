"""
Tracklist que el autor publica en la descripción de su sesión.
"""

import re
from dataclasses import dataclass, replace
from typing import Optional

from src.core.titles import normalize

# Con menos líneas puede ser cualquier otra cosa
MIN_SONGS = 3
# Una lista real no se acerca a estos límites: evitan perder tiempo con textos raros
MAX_LINES = 500
MAX_LINE_LENGTH = 200

_STAMP = r"[\[(]?(?:(\d{1,2}):)?(\d{1,3}):(\d{2})[\])]?"
_LEADING_STAMP = re.compile(rf"^{_STAMP}(?!\d)\s*[-–—|.:]*\s*")
_TRAILING_STAMP = re.compile(rf"\s*[-–—|]*\s*(?<!\d){_STAMP}$")
# "01. ", "1) ", "#3 - ". Un número sin signo solo cuenta si le sigue el minuto
_NUMBER = re.compile(rf"^#?\d{{1,3}}(?:\s*[-.)\]:]+\s+|\s+(?={_STAMP}))")
# El primer guion con un espacio delante. "B-Charme" no se parte
_SEPARATOR = re.compile(r"\s+[-–—]+\s*|[–—]\s+")
_YEAR = re.compile(r"\s*\((?:19|20)\d\d\)$")
_LINK = re.compile(r"https?://|www\.|\S+@\S+\.\w")
_UNKNOWN = {"id", "unknown", "desconocido", "desconocida"}


@dataclass(frozen=True)
class PublishedSong:
    """Una línea de la lista. Sin `title`, el autor tampoco sabe qué suena."""

    artist: str = ""
    title: str = ""               # puede llevar la versión: "Heroes (DJ Juanma Remix)"
    position: Optional[int] = None

    def swapped(self) -> "PublishedSong":
        """La misma línea leída como "Título - Artista"."""
        return replace(self, artist=self.title, title=self.artist)


def read_published(description: str, duration: float) -> list[PublishedSong]:
    """Canciones de la lista, leídas como "Artista - Título". Vacía si no hay ninguna lista."""
    longest = max(_blocks(description.splitlines()[:MAX_LINES]), key=count_songs)
    return _with_reliable_positions(longest, duration) if count_songs(longest) >= MIN_SONGS else []


def count_songs(songs: list[PublishedSong]) -> int:
    return sum(bool(song.title) for song in songs)


def _blocks(lines: list[str]) -> list[list[PublishedSong]]:
    """Grupos de canciones seguidas. Las líneas vacías no los separan; el texto, sí."""
    blocks: list[list[PublishedSong]] = [[]]
    can_be_heading = False
    after_blank = True
    for line in map(str.strip, lines):
        if song := _read_line(line):
            blocks[-1].append(song)
            can_be_heading = count_songs(blocks[-1]) >= MIN_SONGS
        elif line:
            # Una lista puede llevar dentro algún título suelto, como "Parte 2: DJ invitado"
            if not can_be_heading or (after_blank and not line.endswith(":")):
                blocks.append([])
            can_be_heading = False
        after_blank = not line
    return blocks


def _read_line(line: str) -> Optional[PublishedSong]:
    text = " ".join(line.split())
    if len(text) > MAX_LINE_LENGTH or _LINK.search(text):
        return None
    text = _without_number(text)
    position = None
    # Algunas listas ponen también el minuto en el que acaba: "00:00 - 03:20 Artista - Título"
    while match := _LEADING_STAMP.match(text):
        position = _seconds(match) if position is None else position
        text = _without_number(text[match.end():])
    if position is None and (match := _TRAILING_STAMP.search(text)):
        position = _seconds(match)
        text = text[:match.start()]

    parts = _SEPARATOR.split(_YEAR.sub("", text), maxsplit=1)
    artist, title = (part.strip() for part in parts) if len(parts) == 2 else ("", "")
    if artist and title and normalize(title) not in _UNKNOWN:
        return PublishedSong(artist, title, position)
    is_unknown = position is not None or normalize(title) in _UNKNOWN
    return PublishedSong(position=position) if is_unknown else None


def _without_number(text: str) -> str:
    unnumbered = _NUMBER.sub("", text)
    # "666 - Alarma": ahí el número es el artista
    return text if _SEPARATOR.search(text) and not _SEPARATOR.search(unnumbered) else unnumbered


def _seconds(match: re.Match) -> int:
    hours, minutes, seconds = (int(value or 0) for value in match.groups())
    return hours * 3600 + minutes * 60 + seconds


def _with_reliable_positions(songs: list[PublishedSong], duration: float) -> list[PublishedSong]:
    """Quita todos los minutos si alguno es imposible: serán de otra cosa."""
    positions = [song.position for song in songs if song.position is not None]
    if positions == sorted(positions) and all(position < duration for position in positions):
        return songs
    return [replace(song, position=None) for song in songs]
