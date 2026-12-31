"""
Duración y fragmentos del audio descargado, con ffmpeg.
"""

import wave
from array import array
from pathlib import Path

from src.core.sampling import CLIP_SECONDS, ORIGINAL_SPEED
from src.process import running
from src.sources.errors import SourceError

CLIP_RATE = 44100

# Parte de la duración anunciada que debe tener el audio para darlo por completo
MIN_COMPLETE_FRACTION = 0.95

# Nivel por debajo del cual no se oye nada, sobre un máximo de 32.768: unos -60 dB
SILENCE_LEVEL = 30
# Con más, un fragmento se parece a cualquier canción que tenga un silencio (medido en sesiones reales)
MAX_SILENT_SECONDS = 5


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


async def extract_clip(audio: Path, position: int, target: Path, speed: float = ORIGINAL_SPEED) -> None:
    """Guarda en `target` un fragmento en WAV mono de 16 bits a 44,1 kHz.

    Con `speed` menor que 1 suena más lento y más grave, como al frenar un
    plato. Dura lo mismo, así que abarca menos segundos de la sesión.
    """
    await _run(audio.parent, "ffmpeg", "-v", "error", "-nostdin", "-y",
               "-ss", str(position), "-t", str(CLIP_SECONDS * speed), "-i", str(audio),
               "-vn", "-ac", "1", "-af", f"aresample={CLIP_RATE},asetrate={round(CLIP_RATE * speed)}",
               "-ar", str(CLIP_RATE), "-c:a", "pcm_s16le", str(target))


def has_sound(clip: Path) -> bool:
    """Si un fragmento de `extract_clip` suena lo bastante para reconocer algo en él."""
    silent_tenths = 0
    with wave.open(str(clip)) as audio:
        while samples := array("h", audio.readframes(CLIP_RATE // 10)):
            silent_tenths += all(abs(sample) < SILENCE_LEVEL for sample in samples)
    return silent_tenths <= MAX_SILENT_SECONDS * 10


async def _run(home: Path, *command: str) -> bytes:
    async with running(command, home) as process:
        output, _ = await process.communicate()
    if process.returncode != 0:
        raise _unreadable()
    return output


def _unreadable() -> SourceError:
    return SourceError("unreadable_audio", "El audio descargado está dañado o no se puede leer")
