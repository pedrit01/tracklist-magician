"""
Unión de las detecciones sueltas de una sesión en un tracklist.
"""

from dataclasses import dataclass, replace
from math import floor
from typing import Collection, Iterable

from src.core.models import Clip, Confidence, EntryKind, Match, TracklistEntry
from src.core.sampling import CLIP_SECONDS
from src.core.song_names import SongName
from src.core.titles import artist_names, song_key, split_version

# A partir de este tiempo sin reconocer nada se muestra un tramo sin identificar
GAP_SECONDS = 90
# Detecciones del motor necesarias para dar una canción por segura
SURE_DETECTIONS = 2


@dataclass(frozen=True)
class _Detection:
    position: int
    match: Match
    key: tuple[str, str, str]   # artista, título y versión normalizados
    artists: frozenset[str]

    @property
    def is_from_library(self) -> bool:
        return self.match.library_path is not None

    def is_same_song(self, other: "_Detection") -> bool:
        """Basta con el identificador, o con el mismo título y algún artista en común.

        El motor puede tener la misma canción con dos identificadores, uno por
        cada disco en el que ha salido, y no siempre con los mismos artistas.
        """
        if self.is_from_library != other.is_from_library:
            # El motor suele dar otra versión que la del archivo, o escribirla de otra forma
            return _name(self).is_same_song(_name(other))
        same_id = self.match.track_id is not None and self.match.track_id == other.match.track_id
        same_title = self.key[1:] == other.key[1:]
        return same_id or self.key == other.key or (same_title and not self.artists.isdisjoint(other.artists))


@dataclass
class _Group:
    """Detecciones seguidas de la misma canción."""

    first: _Detection
    source: _Detection      # de la que se toman los datos
    covered_until: int      # final del último fragmento, también de los descartados
    detections: int = 1

    def has_same_song(self, detection: _Detection) -> bool:
        return detection.is_same_song(self.first) or detection.is_same_song(self.source)

    def add(self, detection: _Detection) -> None:
        self.detections += 1
        self.covered_until = detection.position + CLIP_SECONDS
        if detection.is_from_library and not self.source.is_from_library:
            self.source = detection     # indica el archivo exacto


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


def separate_unanalyzed(entries: Iterable[TracklistEntry], answered: Collection[int],
                        interval: int) -> list[TracklistEntry]:
    """Separa, en los tramos sin identificar, las partes por las que no se ha llegado a preguntar.

    Args:
        answered: posiciones de los fragmentos que tienen respuesta.
        interval: segundos entre los fragmentos de la pasada principal.
    """
    return [piece for entry in entries
            for piece in (_split(entry, answered, interval) if entry.kind is EntryKind.UNIDENTIFIED else [entry])]


def _split(gap: TracklistEntry, answered: Collection[int], interval: int) -> list[TracklistEntry]:
    pieces, start = [], gap.position
    for missing_from, missing_until in _unanswered(gap, answered, interval):
        if missing_from - start >= GAP_SECONDS:
            pieces.append(replace(gap, position=start, end=missing_from))
        pieces.append(replace(gap, position=missing_from, end=missing_until, analyzed=False))
        start = missing_until
    if not pieces:
        return [gap]
    if gap.end - start >= GAP_SECONDS:
        pieces.append(replace(gap, position=start))
    return pieces


def _unanswered(gap: TracklistEntry, answered: Collection[int], interval: int) -> list[tuple[int, int]]:
    """Partes del tramo sin respuesta, si duran lo bastante para mostrarlas."""
    parts, expected = [], gap.position
    for position in (*sorted(answered), gap.end):
        next_answer = min(position, gap.end)
        if next_answer - expected >= GAP_SECONDS:
            parts.append((expected, next_answer))
        # Cada respuesta vale hasta donde tocaba preguntar otra vez
        expected = max(expected, position + interval)
    return parts


def _detections(clips: Iterable[Clip]) -> list[_Detection]:
    recognized = [clip for clip in clips if clip.match]
    return [_detection(clip) for clip in sorted(recognized, key=lambda clip: clip.position)]


def _detection(clip: Clip) -> _Detection:
    return _Detection(clip.position, clip.match, _key(clip.match), artist_names(clip.match.artist))


def _key(match: Match) -> tuple[str, str, str]:
    return song_key(match.artist, *split_version(match.title))


def _name(detection: _Detection) -> SongName:
    return SongName.of(detection.match.artist, detection.match.title)


def _group(detections: list[_Detection]) -> list[_Group]:
    groups: list[_Group] = []
    for index, detection in enumerate(detections):
        current = groups[-1] if groups else None
        following = detections[index + 1] if index + 1 < len(detections) else None
        clip_end = detection.position + CLIP_SECONDS

        if current and _continues(current, detection):
            current.add(detection)
        elif current and following and _is_isolated(current, detection, following):
            # La canción anterior sigue sonando debajo del falso positivo
            current.covered_until = clip_end
        else:
            groups.append(_Group(first=detection, source=detection, covered_until=clip_end))
    return groups


def _continues(group: _Group, detection: _Detection) -> bool:
    return group.has_same_song(detection) and detection.position - group.covered_until < GAP_SECONDS


def _is_isolated(group: _Group, detection: _Detection, following: _Detection) -> bool:
    """Detección única con la misma canción justo antes y justo después.

    Si la separa de ellas un tramo sin identificar, no hay motivo para dudar
    de que sea otra canción. Tampoco si la ha reconocido la biblioteca y a las
    otras el motor, que se equivoca más.
    """
    is_more_reliable = detection.is_from_library and not group.source.is_from_library
    return (not is_more_reliable and group.has_same_song(following)
            and detection.position - group.covered_until < GAP_SECONDS
            and following.position - (detection.position + CLIP_SECONDS) < GAP_SECONDS)


def _track(group: _Group, end: int) -> TracklistEntry:
    title, version = split_version(group.source.match.title)
    is_sure = group.source.is_from_library or group.detections >= SURE_DETECTIONS
    return TracklistEntry(kind=EntryKind.TRACK, position=group.first.position, end=end, title=title,
                          version=version, detections=group.detections,
                          confidence=Confidence.SURE if is_sure else Confidence.DOUBTFUL, match=group.source.match)


def _unidentified(start: int, end: int) -> TracklistEntry:
    return TracklistEntry(kind=EntryKind.UNIDENTIFIED, position=start, end=end)
