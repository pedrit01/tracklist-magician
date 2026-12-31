"""Canciones inventadas, para probar con el programa real sin guardar música en el repositorio."""

import math
import random
import subprocess
import wave
from array import array
from pathlib import Path

RATE = 8000
SECONDS = 40
_NOTES = [110 * 2 ** (semitones / 12) for semitones in (0, 3, 5, 7, 10, 12, 15, 19, 24, 27)]


def write_song(path: Path, seed: int) -> Path:
    """Melodía al azar con bombo, distinta con cada semilla, en WAV y sin etiquetas."""
    rng = random.Random(seed)
    length = int(RATE * 30 / rng.uniform(140, 170))     # media pulsación
    kick = [0.4 * _tone(55, n) * math.exp(-20 * n / RATE) for n in range(length)]
    notes = [[(_tone(note, n) + 0.4 * _tone(2 * note, n)) * math.exp(-5 * n / RATE) / 7 for n in range(length)]
             for note in _NOTES]
    samples = array("h")
    for beat in range(RATE * SECONDS // length):
        parts = [rng.choice(notes) for _ in range(3)] + ([kick] if beat % 2 == 0 else [])
        samples.extend(int(max(-1, min(1, sum(values))) * 30000) for values in zip(*parts))
    with wave.open(str(path), "wb") as audio:
        audio.setparams((1, 2, RATE, 0, "NONE", ""))
        audio.writeframes(samples.tobytes())
    return path


def cut(song: Path, target: Path, start: int = 10, played_at: float = 1, slowed_to: float = 1) -> Path:
    """Fragmento de 12 segundos, como lo pone un DJ y a la velocidad a la que lo busca la aplicación."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(start), "-i", str(song), "-t", "12", "-af",
                    f"asetrate={round(RATE * played_at * slowed_to)},aresample=44100", str(target)], check=True)
    return target


def _tone(frequency: float, sample: int) -> float:
    return math.sin(2 * math.pi * frequency * sample / RATE)
