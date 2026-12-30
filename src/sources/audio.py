"""
Duración y fragmentos del audio descargado, con ffmpeg.
"""

from pathlib import Path

from src.core.sampling import CLIP_SECONDS
from src.sources.errors import SourceError
from src.sources.process import running

# Parte de la duración anunciada que debe tener el audio para darlo por completo
MIN_COMPLETE_FRACTION = 0.95


async def read_duration(audio: Path) -> float:
    """Duración real del archivo, en segundos."""
    output = await _run(audio.parent, "ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=noprint_wrappers=1:nokey=1", str(audio))
    try:
        return float(output)
    except ValueError:
        raise _unreadable() from None


def check_complete(duration: float, announced: float) -> None:
    """Rechaza los avances: algunas plataformas solo entregan los primeros segundos."""
    if duration < announced * MIN_COMPLETE_FRACTION:
        raise SourceError("incomplete_audio", "La plataforma solo ofrece un avance de esta sesión, no el audio completo")


async def extract_clip(audio: Path, position: int, target: Path) -> None:
    """Guarda en `target` un fragmento en WAV mono de 16 bits a 44,1 kHz."""
    await _run(audio.parent, "ffmpeg", "-v", "error", "-nostdin", "-y",
               "-ss", str(position), "-i", str(audio), "-t", str(CLIP_SECONDS),
               "-vn", "-ac", "1", "-ar", "44100", "-c:a", "pcm_s16le", str(target))


async def _run(home: Path, *command: str) -> bytes:
    async with running(command, home) as process:
        output, _ = await process.communicate()
    if process.returncode != 0:
        raise _unreadable()
    return output


def _unreadable() -> SourceError:
    return SourceError("unreadable_audio", "El audio descargado está dañado o no se puede leer")
