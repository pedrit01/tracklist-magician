"""
Qué fragmentos de la sesión se envían al motor.
"""

from enum import StrEnum
from itertools import pairwise
from math import floor
from typing import Iterable

from src.core.models import EntryKind, TracklistEntry

# Ventana que usa Shazam; con 15 segundos o más no encuentra nada
CLIP_SECONDS = 12

# Velocidades a las que se prueba un fragmento. En hardcore y newstyle los DJ aceleran
# los temas, y el motor solo los reconoce al ralentizarlos (medido en sesiones reales)
ORIGINAL_SPEED = 1.0
SPEEDS = (ORIGINAL_SPEED, 0.94, 0.88)


class Precision(StrEnum):
    FAST = "fast"
    NORMAL = "normal"
    THOROUGH = "thorough"


INTERVAL_SECONDS = {Precision.FAST: 60, Precision.NORMAL: 30, Precision.THOROUGH: 15}


class SetTooShortError(ValueError):
    """La sesión no llega a la duración de un fragmento."""


def first_pass(duration: float, precision: Precision) -> list[int]:
    """Comienzo de cada fragmento de la pasada principal.

    Todos caben enteros en la sesión: si el último se saldría, se adelanta.
    """
    if duration < CLIP_SECONDS:
        raise SetTooShortError(f"La sesión dura menos de {CLIP_SECONDS} segundos")
    last_start = floor(duration - CLIP_SECONDS)
    positions = []
    position = 0
    while position < duration:
        positions.append(min(position, last_start))
        position += INTERVAL_SECONDS[precision]
    return positions


def second_pass(tried: Iterable[int], entries: Iterable[TracklistEntry]) -> list[int]:
    """Puntos medios entre los fragmentos ya probados que caen en un tramo sin identificar."""
    gaps = [entry for entry in entries if entry.kind is EntryKind.UNIDENTIFIED]
    middles = [(before + after) // 2 for before, after in pairwise(sorted(set(tried))) if after - before > 1]
    return [middle for middle in middles
            if any(gap.position <= middle and middle + CLIP_SECONDS <= gap.end for gap in gaps)]


def speeds_from(preferred: float) -> tuple[float, ...]:
    """Todas las velocidades, empezando por la indicada."""
    return (preferred, *(speed for speed in SPEEDS if speed != preferred))


def max_requests(duration: float, precision: Precision, speeds: int = 1) -> int:
    """Máximo de peticiones contando la segunda pasada, sin los reintentos por error.

    Args:
        speeds: velocidades que se prueban en la pasada principal. La segunda usa solo una.
    """
    return (speeds + 1) * len(first_pass(duration, precision))
