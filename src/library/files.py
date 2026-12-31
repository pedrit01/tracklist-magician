"""
Archivos de audio del usuario: cuáles hay, qué dicen sus etiquetas y cómo leer los que tienen defectos.
"""

import json
import os
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Collection, Iterator, Optional

from src.process import running

AUDIO_EXTENSIONS = {".mp3", ".flac", ".wav", ".aif", ".aiff", ".m4a", ".aac", ".ogg", ".opus", ".wma"}

# Lo que dura menos es una muestra, y lo que dura más, una mezcla. Medido en una
# biblioteca real: la canción más larga dura 17 minutos
MIN_SONG_SECONDS = 30
MAX_SONG_SECONDS = 20 * 60

_MAX_TAG_LENGTH = 500


@dataclass(frozen=True)
class AudioFile:
    """Si cambian el tamaño o la fecha, es que el contenido es otro."""

    path: str       # desde la carpeta de música
    size: int
    modified: int   # segundos


@dataclass(frozen=True)
class AudioDetails:
    duration: Optional[float]   # None si el archivo no se puede leer
    artist: str = ""
    title: str = ""

    @property
    def is_song(self) -> bool:
        return self.duration is not None and MIN_SONG_SECONDS <= self.duration <= MAX_SONG_SECONDS


def find_audio(folder: Path, excluded: Collection[str] = ()) -> list[AudioFile]:
    """Archivos de audio de una carpeta y sus subcarpetas, salvo las que tengan un nombre excluido.

    Raises:
        OSError: no se ha podido leer entera. Devolver una parte haría creer
            que las demás canciones se han borrado.
    """
    names = {_comparable(name) for name in excluded}
    root = f"{folder}/"
    return [_audio_file(entry, root) for entry in _walk(root, names)]


async def read_details(path: Path) -> AudioDetails:
    """Duración y etiquetas de un archivo."""
    # Solo la pista de audio: la carátula es otra, con su propio título
    output = await _run(path.parent, "ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                        "format=duration:format_tags=artist,title:stream=codec_type:stream_tags=artist,title",
                        "-of", "json", str(path))
    data = json.loads(output or "{}")
    streams, container = data.get("streams"), data.get("format", {})
    if not streams:
        return AudioDetails(duration=None)
    # En ogg y opus las etiquetas van en la pista
    tags = {name.lower(): value.strip()[:_MAX_TAG_LENGTH] for source in (streams[0], container)
            for name, value in source.get("tags", {}).items()}
    duration = container.get("duration")
    return AudioDetails(float(duration) if duration else None, tags.get("artist", ""), tags.get("title", ""))


async def convert(path: Path, target: Path) -> bool:
    """Guarda el sonido en un WAV corriente. Devuelve si ha podido leerlo.

    ffmpeg tolera defectos por los que Olaf rechaza un archivo.
    """
    output = await _run(target.parent, "nice", "-n", "19", "ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(path),
                        "-vn", "-ac", "1", "-ar", "8000", "-c:a", "pcm_s16le", str(target))
    return output is not None


async def _run(home: Path, *command: str) -> Optional[str]:
    """Lo que escribe el programa, o None si falla."""
    async with running(command, home) as process:
        output, _ = await process.communicate()
    return output.decode(errors="replace") if process.returncode == 0 else None


def _walk(folder: str, excluded: Collection[str]) -> Iterator[os.DirEntry]:
    with os.scandir(folder) as entries:
        for entry in entries:
            # Entre los ocultos están los "._" que deja macOS, con el mismo nombre que la canción
            if entry.name.startswith(".") or not _is_plain(entry.name):
                continue
            if entry.is_dir(follow_symlinks=False):
                if _comparable(entry.name) not in excluded:
                    yield from _walk(entry.path, excluded)
            elif os.path.splitext(entry.name)[1].lower() in AUDIO_EXTENSIONS and entry.is_file():
                yield entry


def _audio_file(entry: os.DirEntry, root: str) -> AudioFile:
    details = entry.stat()
    return AudioFile(entry.path.removeprefix(root), details.st_size, int(details.st_mtime))


def _is_plain(name: str) -> bool:
    """Sin saltos de línea ni letras ilegibles: Olaf recibe un nombre por línea."""
    return not any(unicodedata.category(char) in ("Cc", "Cs") for char in name)


def _comparable(name: str) -> str:
    # macOS puede guardar las tildes aparte de su letra
    return unicodedata.normalize("NFC", name).casefold()
