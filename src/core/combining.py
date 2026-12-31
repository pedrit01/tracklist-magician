"""
Une lo que ha reconocido el motor con el tracklist que publica el autor.
"""

from dataclasses import replace
from math import floor

from src.core.merging import GAP_SECONDS
from src.core.models import Confidence, EntryKind, ListStatus, Match, TracklistEntry
from src.core.published import PublishedSong, count_songs
from src.core.song_names import SongName
from src.core.titles import normalize, split_version

# Canciones que tienen que seguir el orden de la lista para fiarse de ella
MIN_ALIGNED = 2
# Canciones seguras que, si ninguna está en la lista, demuestran que es de otra cosa
CONTRADICTING_SONGS = 3

_VARIOUS_ARTISTS = {"various artists", "varios artistas", "va"}


def combine(entries: list[TracklistEntry], published: list[PublishedSong], duration: float) -> list[TracklistEntry]:
    """Confirma, corrige, señala y completa las entradas con la lista del autor.

    Devuelve las entradas por orden de minuto y sin solaparse. Si la lista no
    encaja con lo reconocido, solo confirma las canciones que coinciden.
    """
    tracks = [entry for entry in entries if entry.kind is EntryKind.TRACK]
    detected = [SongName.of(entry.match.artist, entry.title) for entry in tracks]
    songs, names, aligned = _best_reading(detected, published)
    listed = {index for index, name in enumerate(detected) if any(name.is_same_song(other) for other in names)}

    trusted = _is_trusted(tracks, songs, aligned, listed)
    if trusted:
        for index, song_index in aligned.items():
            tracks[index] = _with_listed_artist(tracks[index], songs[song_index], detected[index], names[song_index])
        listed |= aligned.keys()
    can_flag = trusted and 2 * count_songs(songs) >= len(tracks)
    tracks = [_annotated(track, index in listed, can_flag) for index, track in enumerate(tracks)]

    gaps = [entry for entry in entries if entry.kind is EntryKind.UNIDENTIFIED]
    proposals = _proposals(tracks, songs, aligned, gaps, duration) if trusted else []
    return _arrange(tracks, proposals, gaps)


# --- Comparar ---------------------------------------------------------------------------

def _best_reading(detected: list[SongName], published: list[PublishedSong]
                  ) -> tuple[list[PublishedSong], list[SongName], dict[int, int]]:
    """Lee la lista como "Artista - Título" o al revés, según lo que encaje mejor con lo reconocido."""
    readings = []
    for songs in (published, [song.swapped() for song in published]):
        names = [SongName.of(song.artist, song.title) for song in songs]
        readings.append((songs, names, _align(detected, names)))
    return max(readings, key=lambda reading: len(reading[2]))


def _align(detected: list[SongName], names: list[SongName]) -> dict[int, int]:
    """Mayor secuencia de canciones en el mismo orden en los dos lados: {reconocida: de la lista}."""
    same = [[name.has_same_title(other) or name.is_same_song(other) for other in names] for name in detected]
    # longest[i][j]: canciones en común desde la reconocida i y la publicada j
    longest = [[0] * (len(names) + 1) for _ in range(len(detected) + 1)]
    for i in reversed(range(len(detected))):
        for j in reversed(range(len(names))):
            longest[i][j] = max(longest[i + 1][j], longest[i][j + 1], same[i][j] + longest[i + 1][j + 1])
    pairs, i, j = {}, 0, 0
    while i < len(detected) and j < len(names):
        if same[i][j] and longest[i][j] == 1 + longest[i + 1][j + 1]:
            pairs[i] = j
            i, j = i + 1, j + 1
        elif longest[i][j] == longest[i + 1][j]:
            i += 1
        else:
            j += 1
    return pairs


def _is_trusted(tracks: list[TracklistEntry], songs: list[PublishedSong], aligned: dict[int, int],
                listed: set[int]) -> bool:
    if len(aligned) >= MIN_ALIGNED:
        return True
    has_positions = any(song.position is not None for song in songs)
    sure = sum(track.confidence is Confidence.SURE for track in tracks)
    return has_positions and (bool(aligned or listed) or sure < CONTRADICTING_SONGS)


# --- Lo reconocido -----------------------------------------------------------------------

def _with_listed_artist(track: TracklistEntry, song: PublishedSong, detected: SongName,
                        listed: SongName) -> TracklistEntry:
    if detected.is_by_same_artist(listed):
        return track
    artist = normalize(track.match.artist)
    if not artist or artist in _VARIOUS_ARTISTS:
        return replace(track, match=replace(track.match, artist=song.artist))
    if track.match.library_path:
        return track    # la grabación es esta, aunque la lista escriba otro artista
    # Es la grabación de otro artista: sus datos no valen para esta
    title, version = split_version(song.title)
    return replace(track, title=title, version=version, match=Match(artist=song.artist, title=song.title))


def _annotated(track: TracklistEntry, is_listed: bool, can_flag: bool) -> TracklistEntry:
    if is_listed:
        return replace(track, confidence=Confidence.SURE, list_status=ListStatus.LISTED)
    return replace(track, list_status=ListStatus.UNLISTED) if can_flag else track


# --- Lo que falta ---------------------------------------------------------------------------

def _proposals(tracks: list[TracklistEntry], songs: list[PublishedSong], aligned: dict[int, int],
               gaps: list[TracklistEntry], duration: float) -> list[TracklistEntry]:
    """Canciones de la lista sin reconocer, cada una hasta donde empieza la siguiente de la lista."""
    end_of_set = floor(duration)
    track_of = {song_index: tracks[index] for index, song_index in aligned.items()}
    starts = _starts(songs, track_of, gaps, end_of_set)
    proposals = []
    for index, song in enumerate(songs):
        if index in track_of or not song.title:
            continue
        title, version = split_version(song.title)
        status = ListStatus.PROPOSED if song.position is not None else ListStatus.PROPOSED_NEARBY
        end = max(starts[index], starts[index + 1] if index + 1 < len(songs) else end_of_set)
        proposals.append(TracklistEntry(
            kind=EntryKind.TRACK, position=starts[index], end=end, title=title, version=version,
            confidence=Confidence.DOUBTFUL, match=Match(artist=song.artist, title=song.title), list_status=status))
    return proposals


def _starts(songs: list[PublishedSong], track_of: dict[int, TracklistEntry], gaps: list[TracklistEntry],
            end_of_set: int) -> list[int]:
    """Comienzo de cada canción de la lista. Las que no lo tienen se reparten entre sus vecinas."""
    starts = [track_of[index].position if index in track_of else song.position for index, song in enumerate(songs)]
    index = 0
    while index < len(starts):
        if starts[index] is not None:
            index += 1
            continue
        following = next((later for later in range(index, len(starts)) if starts[later] is not None), len(starts))
        limit = starts[following] if following < len(starts) else end_of_set
        first = index
        if index == 0:
            begin = _first_gap(gaps, 0, limit)
        elif index - 1 in track_of:
            begin = _first_gap(gaps, track_of[index - 1].end, limit)
        else:
            # De la anterior solo se sabe cuándo empieza: también le toca una parte
            first, begin = index - 1, starts[index - 1]
        space = max(0, limit - begin)
        for pending in range(index, following):
            starts[pending] = begin + space * (pending - first) // (following - first)
        index = following
    return starts


def _first_gap(gaps: list[TracklistEntry], begin: int, limit: int) -> int:
    """Donde no se reconoció nada es más probable que estén las canciones que faltan."""
    return next((max(begin, gap.position) for gap in gaps if gap.end > begin and gap.position < limit), begin)


# --- Resultado ----------------------------------------------------------------------------------

def _arrange(tracks: list[TracklistEntry], proposals: list[TracklistEntry],
             gaps: list[TracklistEntry]) -> list[TracklistEntry]:
    # Con el mismo minuto, antes la propuesta: es la que no ha dejado hueco para reconocerla
    songs = sorted([*proposals, *tracks], key=lambda entry: entry.position)
    ends = [following.position for following in songs[1:]]
    songs = [replace(song, end=min(song.end, end)) for song, end in zip(songs, [*ends, float("inf")])]
    remaining = [piece for gap in gaps for piece in _uncovered(gap, songs)]
    return sorted([*songs, *remaining], key=lambda entry: (entry.position, entry.end))


def _uncovered(gap: TracklistEntry, songs: list[TracklistEntry]) -> list[TracklistEntry]:
    """Partes del tramo en las que no hay ninguna canción propuesta."""
    pieces, start = [], gap.position
    for song in songs:
        if song.end <= start or song.position >= gap.end:
            continue
        pieces.append((start, song.position))
        start = song.end
    pieces.append((start, gap.end))
    return [replace(gap, position=begin, end=end) for begin, end in pieces if end - begin >= GAP_SECONDS]
