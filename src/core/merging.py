"""
Unión de las detecciones sueltas de una sesión en un tracklist.
"""

from dataclasses import dataclass
from math import floor
from typing import Iterable

from src.core.models import Clip, Confidence, EntryKind, Match, TracklistEntry
from src.core.sampling import CLIP_SECONDS
from src.core.titles import artist_names, song_key, split_version

# A partir de este tiempo sin reconocer nada se muestra un tramo sin identificar
GAP_SECONDS = 90
# Detecciones necesarias para dar una canción por segura
SURE_DETECTIONS = 2


@dataclass(frozen=True)
class _Detection:
    position: int
    match: Match
    key: tuple[str, str, str]   # artista, título y versión normalizados
    artists: frozenset[str]

    def is_same_song(self, other: "_Detection") -> bool:
        """Basta con el identificador, o con el mismo título y algún artista en común.

        El motor puede tener la misma canción con dos identificadores, uno por
        cada disco en el que ha salido, y no siempre con los mismos artistas.
        """
        same_id = self.match.track_id is not None and self.match.track_id == other.match.track_id
        same_title = self.key[1:] == other.key[1:]
        return same_id or self.key == other.key or (same_title and not self.artists.isdisjoint(other.artists))


@dataclass
class _Group:
    """Detecciones seguidas de la misma canción."""

    first: _Detection
    covered_until: int      # final del último fragmento, también de los descartados
    detections: int = 1


def is_same_song(match: Match, other: Match) -> bool:
    """Si dos respuestas del motor nombran la misma canción."""
    first, second = (_detection(Clip(0, item)) for item in (match, other))
    return first.is_same_song(second)


def build_entries(clips: Iterable[Clip], duration: float) -> list[TracklistEntry]:
    """Canciones y tramos sin identificar, por orden de minuto y sin solaparse."""
    end_of_set = floor(duration)
    groups = _group(_detections(clips))
    if not groups:
        return [_unidentified(0, end_of_set)]

    entries: list[TracklistEntry] = []
    covered_until = 0
    # El comienzo del grupo siguiente limita el final de cada canción
    starts = [group.first.position for group in groups[1:]] + [end_of_set]
    for group, next_start in zip(groups, starts):
        if group.first.position - covered_until >= GAP_SECONDS:
            entries.append(_unidentified(covered_until, group.first.position))
        entries.append(_track(group, min(group.covered_until, next_start)))
        covered_until = group.covered_until
    if end_of_set - covered_until >= GAP_SECONDS:
        entries.append(_unidentified(covered_until, end_of_set))
    return entries


def _detections(clips: Iterable[Clip]) -> list[_Detection]:
    recognized = [clip for clip in clips if clip.match]
    return [_detection(clip) for clip in sorted(recognized, key=lambda clip: clip.position)]


def _detection(clip: Clip) -> _Detection:
    return _Detection(clip.position, clip.match, _key(clip.match), artist_names(clip.match.artist))


def _key(match: Match) -> tuple[str, str, str]:
    return song_key(match.artist, *split_version(match.title))


def _group(detections: list[_Detection]) -> list[_Group]:
    groups: list[_Group] = []
    for index, detection in enumerate(detections):
        current = groups[-1] if groups else None
        following = detections[index + 1] if index + 1 < len(detections) else None
        clip_end = detection.position + CLIP_SECONDS

        if current and _continues(current, detection):
            current.detections += 1
            current.covered_until = clip_end
        elif current and following and _is_isolated(current, detection, following):
            # La canción anterior sigue sonando debajo del falso positivo
            current.covered_until = clip_end
        else:
            groups.append(_Group(first=detection, covered_until=clip_end))
    return groups


def _continues(group: _Group, detection: _Detection) -> bool:
    return detection.is_same_song(group.first) and detection.position - group.covered_until < GAP_SECONDS


def _is_isolated(group: _Group, detection: _Detection, following: _Detection) -> bool:
    """Detección única con la misma canción justo antes y justo después.

    Si la separa de ellas un tramo sin identificar, no hay motivo para dudar
    de que sea otra canción.
    """
    return (following.is_same_song(group.first)
            and detection.position - group.covered_until < GAP_SECONDS
            and following.position - (detection.position + CLIP_SECONDS) < GAP_SECONDS)


def _track(group: _Group, end: int) -> TracklistEntry:
    title, version = split_version(group.first.match.title)
    confidence = Confidence.SURE if group.detections >= SURE_DETECTIONS else Confidence.DOUBTFUL
    return TracklistEntry(kind=EntryKind.TRACK, position=group.first.position, end=end, title=title,
                          version=version, detections=group.detections, confidence=confidence,
                          match=group.first.match)


def _unidentified(start: int, end: int) -> TracklistEntry:
    return TracklistEntry(kind=EntryKind.UNIDENTIFIED, position=start, end=end)
