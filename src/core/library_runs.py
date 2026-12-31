"""
Qué canciones de la biblioteca suenan en una sesión, según a qué archivos se parecen sus fragmentos.

Que un fragmento se parezca a un archivo no basta: los temas de hardcore y newstyle
comparten bombos y bucles. Hace falta que varios seguidos avancen por el archivo
al ritmo de la sesión, o que uno solo se parezca mucho.
"""

from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable, Mapping, Optional

from src.core.song_names import SongName

# Separación máxima entre dos fragmentos de la misma canción
MAX_GAP_SECONDS = 90
# Parecido con el que basta un solo fragmento
CLEAR_SCORE = 0.25
# Diferencia admitida entre lo que avanza el archivo y lo que debería, por segundo de sesión
RATE_TOLERANCE = 0.05
# Letras en común al principio para que un título sea el otro con la versión al lado
MIN_COMMON_START = 4


@dataclass(frozen=True)
class Hit:
    """Parecido de un fragmento de la sesión con un archivo de la biblioteca."""

    file_id: int
    score: float       # de 0 a 1
    offset: float      # segundo del archivo que suena al empezar el fragmento
    rate: float        # segundos del archivo que suenan en cada segundo de la sesión


@dataclass
class _Run:
    """Fragmentos que avanzan por el mismo archivo al ritmo de la sesión."""

    file_id: int
    hits: dict[int, Hit]    # por su posición en la sesión, en orden

    @property
    def first(self) -> int:
        return next(iter(self.hits))

    @property
    def last(self) -> int:
        return next(reversed(self.hits))

    @property
    def weight(self) -> tuple[int, float]:
        return len(self.hits), sum(hit.score for hit in self.hits.values())

    @property
    def is_accepted(self) -> bool:
        return len(self.hits) > 1 or self.hits[self.first].score >= CLEAR_SCORE

    def continues_with(self, position: int, hit: Hit) -> bool:
        elapsed = position - self.last
        if not 0 < elapsed <= MAX_GAP_SECONDS:
            return False
        previous = self.hits[self.last]
        advance = (hit.offset - previous.offset) / elapsed
        return abs(advance - (previous.rate + hit.rate) / 2) < RATE_TOLERANCE


@dataclass
class _Song:
    """Una canción, que puede estar en varios archivos: los de los recopilatorios, otra calidad…"""

    file_id: int       # el que más coincide
    name: SongName
    runs: list[_Run]

    def is_near(self, run: _Run) -> bool:
        return any(run.first - own.last < MAX_GAP_SECONDS and own.first - run.last < MAX_GAP_SECONDS
                   for own in self.runs)

    def score_at(self, position: int) -> float:
        return max((run.hits[position].score for run in self.runs if position in run.hits), default=0)

    def spans(self, position: int) -> bool:
        return any(run.first <= position <= run.last for run in self.runs)


def find_songs(hits: Mapping[int, Iterable[Hit]], titles: Mapping[int, str]) -> dict[int, int]:
    """Archivo que suena en cada fragmento reconocido, por su posición.

    Args:
        hits: archivos a los que se parece cada fragmento. Puede repetirse uno, si
            el fragmento se ha buscado a varias velocidades.
        titles: título de cada archivo.
    """
    songs = _group_by_song(_find_runs(hits), titles)
    playing = {position: _song_at(position, songs) for position in sorted(hits)}
    return {position: song.file_id for position, song in playing.items() if song}


def _find_runs(hits: Mapping[int, Iterable[Hit]]) -> list[_Run]:
    runs_of_file: defaultdict[int, list[_Run]] = defaultdict(list)
    for position in sorted(hits):
        for hit in hits[position]:
            runs = runs_of_file[hit.file_id]
            open_runs = [run for run in runs if run.continues_with(position, hit)]
            if open_runs:
                max(open_runs, key=lambda run: run.weight).hits[position] = hit
            else:
                runs.append(_Run(hit.file_id, {position: hit}))
    return [run for runs in runs_of_file.values() for run in runs if run.is_accepted]


def _group_by_song(runs: Iterable[_Run], titles: Mapping[int, str]) -> list[_Song]:
    """Canciones, empezando por la que se reconoce en más fragmentos."""
    songs: list[_Song] = []
    for run in sorted(runs, key=lambda run: run.weight, reverse=True):
        name = SongName.of("", titles[run.file_id])
        copy = next((song for song in songs if song.is_near(run) and _is_copy(song.name, name)), None)
        if copy:
            copy.runs.append(run)
        else:
            songs.append(_Song(run.file_id, name, [run]))
    return songs


def _is_copy(name: SongName, other: SongName) -> bool:
    """Títulos parecidos, o uno que sigue al otro: "Hardventure" y "Hardventure technoboy remix"."""
    return name.has_similar_title(other) or any(
        min(len(mine), len(theirs)) >= MIN_COMMON_START and (mine.startswith(theirs) or theirs.startswith(mine))
        for mine in name.titles for theirs in other.titles)


def _song_at(position: int, songs: list[_Song]) -> Optional[_Song]:
    """En una mezcla de dos canciones, la que se oye con más claridad."""
    clearest = max(songs, key=lambda song: song.score_at(position), default=None)
    if clearest and clearest.score_at(position):
        return clearest
    return next((song for song in songs if song.spans(position)), None)
