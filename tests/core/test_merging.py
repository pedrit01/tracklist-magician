import random

import pytest

from src.core.merging import GAP_SECONDS, build_entries, separate_unanalyzed
from src.core.models import Clip, Confidence, EntryKind, Match
from src.core.sampling import CLIP_SECONDS, INTERVAL_SECONDS, Precision, first_pass

NOTHING = "-"


def clips(sequence, interval=30, start=0):
    """Un fragmento por letra: "AA-B" son dos de A, uno sin reconocer y uno de B."""
    return [Clip(start + index * interval, None if name == NOTHING else Match(f"Artista {name}", name, track_id=name))
            for index, name in enumerate(sequence)]


def build(sequence, interval=30):
    return build_entries(clips(sequence, interval), len(sequence) * interval)


def summary(entries):
    """Letras de las canciones, con "-" en los tramos sin identificar."""
    return "".join(entry.title or NOTHING for entry in entries)


def from_library(artist, title):
    return Match(artist, title, library_path=f"{artist}/{title}.mp3")


# --- Unir ----------------------------------------------------------------------

def test_long_track_is_one_entry():
    [entry] = build("AAAAAAAA")
    assert (entry.title, entry.detections) == ("A", 8)


def test_missed_clip_in_the_middle():
    [entry] = build("AA-A")
    assert entry.detections == 3


def test_track_played_twice():
    entries = build("AABBCCAA")
    assert summary(entries) == "ABCA"
    assert [entry.detections for entry in entries] == [2, 2, 2, 2]


def test_same_track_on_both_sides_of_a_gap():
    assert summary(build("AA------AA")) == "A-A"


def test_versions_are_different_tracks():
    entries = build_entries([Clip(0, Match("Bossma 7", "Heroes")),
                             Clip(30, Match("Bossma 7", "Heroes (DJ Juanma Remix)"))], 60)
    assert [(entry.title, entry.version) for entry in entries] == [("Heroes", ""), ("Heroes", "DJ Juanma Remix")]


def test_without_id_the_text_decides():
    [entry] = build_entries([Clip(0, Match("Bossma 7", "Canción")), Clip(30, Match("BOSSMA 7", "cancion"))], 60)
    assert entry.detections == 2


def test_same_id_with_different_text():
    [entry] = build_entries([Clip(0, Match("Bossma 7", "Heroes", track_id="1")),
                             Clip(30, Match("Bossma Seven", "Heroes", track_id="1"))], 60)
    assert entry.detections == 2


def test_same_text_with_different_ids():
    [entry] = build_entries([Clip(0, Match("Bossma 7", "Heroes", track_id="single")),
                             Clip(30, Match("Bossma 7", "Heroes", track_id="recopilatorio"))], 60)
    assert entry.detections == 2


def test_same_title_with_an_artist_in_common():
    [entry] = build_entries([Clip(0, Match("Fred again.. & Delilah Montagu", "Delilah (pull me out of this)", "1")),
                             Clip(30, Match("Fred again..", "Delilah (pull me out of this) [Mixed]", "2"))], 60)
    assert (entry.title, entry.version, entry.detections) == ("Delilah (pull me out of this)", "", 2)
    assert entry.match.artist == "Fred again.. & Delilah Montagu"


@pytest.mark.parametrize("artist, title", [("Otra", "Heroes"), ("Bossma 7", "Heroes (VIP)"), ("Bossma", "Heroes")])
def test_similar_songs_are_not_joined(artist, title):
    entries = build_entries([Clip(0, Match("Bossma 7 & Alguien", "Heroes")), Clip(30, Match(artist, title))], 60)
    assert len(entries) == 2


def test_clips_can_arrive_in_any_order():
    ordered = clips("AA-BBC")
    assert build_entries(reversed(ordered), 180) == build_entries(ordered, 180)


# --- Descartar --------------------------------------------------------------------

@pytest.mark.parametrize("interval", INTERVAL_SECONDS.values())
def test_isolated_detection_is_dropped(interval):
    [entry] = build("AABAA", interval)
    assert (entry.title, entry.detections) == ("A", 4)


def test_single_detection_between_different_tracks_is_kept():
    entries = build("AABCC")
    assert summary(entries) == "ABC"
    assert entries[1].confidence is Confidence.DOUBTFUL


def test_two_detections_are_not_isolated():
    assert summary(build("AABBAA")) == "ABA"


def test_detection_separated_by_gaps_is_kept():
    assert summary(build("AA-----B-----AA")) == "A-B-A"


# --- Minuto y confianza ---------------------------------------------------------------

def test_position_is_the_first_clip_that_recognized_it():
    entries = build_entries(clips("AAA", start=270), 360)
    track = entries[-1]
    assert (track.position, track.end) == (270, 342)
    assert track.confidence is Confidence.SURE


@pytest.mark.parametrize("sequence, confidence", [("A", Confidence.DOUBTFUL), ("AA", Confidence.SURE)])
def test_confidence_depends_on_the_detections(sequence, confidence):
    [entry] = build(sequence)
    assert entry.confidence is confidence


# --- Tramos sin identificar ------------------------------------------------------------

def test_gap_between_tracks():
    # A acaba en 20:12 y B empieza en 24:00
    entries = build_entries([Clip(1170, Match("A", "A")), Clip(1200, Match("A", "A")),
                             Clip(1440, Match("B", "B"))], 1452)
    gap = entries[2]
    assert (gap.kind, gap.position, gap.end) == (EntryKind.UNIDENTIFIED, 1212, 1440)


@pytest.mark.parametrize("seconds, shown", [(48, False), (89, False), (90, True)])
def test_gap_length(seconds, shown):
    second = CLIP_SECONDS + seconds
    entries = build_entries([Clip(0, Match("A", "A")), Clip(second, Match("B", "B"))], second + CLIP_SECONDS)
    assert summary(entries) == ("A-B" if shown else "AB")


def test_gaps_at_the_beginning_and_the_end():
    entries = build("----AA-----")
    assert summary(entries) == "-A-"
    assert (entries[0].position, entries[0].end) == (0, 120)
    assert (entries[2].position, entries[2].end) == (162, 330)


@pytest.mark.parametrize("sequence", ["----------", "-", ""])
def test_nothing_recognized(sequence):
    [entry] = build_entries(clips(sequence), 45)
    assert (entry.kind, entry.position, entry.end) == (EntryKind.UNIDENTIFIED, 0, 45)


# --- Propiedades que se cumplen siempre ----------------------------------------------------

@pytest.mark.parametrize("seed", range(600))
def test_entries_are_ordered_and_cover_the_set(seed):
    generator = random.Random(seed)
    duration = generator.uniform(CLIP_SECONDS, 4000)
    positions = first_pass(duration, generator.choice(list(Precision)))
    names = generator.choice(["A-", "AB-", "ABCD-", "AB------", "ABCDEFGH"])
    sample = [Clip(position, None if name == NOTHING else Match(name, name))
              for position in positions for name in [generator.choice(names)]]

    entries = build_entries(sample, duration)

    assert entries
    assert entries[0].position >= 0
    assert entries[-1].end <= duration
    for entry in entries:
        assert entry.position < entry.end
    for before, after in zip(entries, entries[1:]):
        assert before.end <= after.position
        assert after.position - before.end < GAP_SECONDS
        # Dos entradas seguidas nunca son la misma canción ni dos tramos
        assert before.title != after.title
    # Ninguna canción aparece donde no se detectó
    detected = {(clip.position, clip.match.title) for clip in sample if clip.match}
    tracks = [entry for entry in entries if entry.kind is EntryKind.TRACK]
    assert {(track.position, track.title) for track in tracks} <= detected
    assert sum(track.detections for track in tracks) <= len(detected)


# --- Biblioteca y motor ------------------------------------------------------------

REASON = from_library("Ian Van Dahl", "Reason (Extended Mix)")


@pytest.mark.parametrize("matches", [
    [REASON, REASON, Match("Ian Van Dahl", "Reason")],
    [Match("Ian Van Dahl", "Reason (Radio Edit)"), REASON, Match("Ian van Dahl", "Reason")],
    [Match("Ian Van Dahl", "Reasons"), REASON, REASON],
])
def test_the_engine_gives_another_version_of_a_file(matches):
    [entry] = build_entries([Clip(30 * index, match) for index, match in enumerate(matches)], 90)
    assert (entry.position, entry.detections, entry.title, entry.version) == (0, 3, "Reason", "Extended Mix")
    assert entry.match.library_path == REASON.library_path


@pytest.mark.parametrize("other", [Match("Diamond", "Reason"), Match("Ian Van Dahl", "Castles In The Sky")])
def test_another_song_of_the_engine_is_not_joined_to_a_file(other):
    assert len(build_entries([Clip(0, REASON), Clip(30, REASON), Clip(60, other)], 90)) == 2


def test_one_detection_of_the_library_is_sure():
    [first, second] = build_entries([Clip(0, REASON), Clip(30, Match("B", "Otra"))], 60)
    assert (first.confidence, second.confidence) == (Confidence.SURE, Confidence.DOUBTFUL)


def test_only_the_library_can_correct_the_library():
    around, other = Match("A", "Uno"), Match("B", "Dos")
    around_file, other_file = from_library("A", "Uno"), from_library("B", "Dos")
    titles = {(first, middle): [entry.title for entry in build_entries([Clip(0, first), Clip(30, middle), Clip(60, first)], 90)]
              for first in (around, around_file) for middle in (other, other_file)}
    assert titles == {(around, other): ["Uno"], (around, other_file): ["Uno", "Dos", "Uno"],
                      (around_file, other): ["Uno"], (around_file, other_file): ["Uno"]}


# --- Tramos sin analizar --------------------------------------------------------------

def build_stopped(sequence, extra=(), interval=30, duration=600):
    """Análisis que solo ha llegado a los fragmentos de `sequence`, y a los de `extra`."""
    answered = [*clips(sequence, interval), *extra]
    return separate_unanalyzed(build_entries(answered, duration), [clip.position for clip in answered], interval)


def stretches(entries):
    return [(entry.position, entry.end, entry.analyzed) for entry in entries if entry.kind is EntryKind.UNIDENTIFIED]


def test_stopped_while_nothing_was_recognized():
    entries = build_stopped("AA----")
    assert summary(entries) == "A--"
    assert stretches(entries) == [(42, 180, True), (180, 600, False)]


def test_stopped_while_a_song_was_playing():
    # Los 18 segundos entre el final del fragmento y el siguiente son muy pocos para otro tramo
    assert stretches(build_stopped("AAAA")) == [(120, 600, False)]


def test_stopped_at_the_beginning():
    assert stretches(build_stopped("-")) == [(30, 600, False)]


def test_the_library_recognizes_songs_further_on():
    song = from_library("B", "B")
    entries = build_stopped("AA-----", extra=[Clip(330, song), Clip(360, song)])
    assert summary(entries) == "A--B-"
    assert stretches(entries) == [(42, 210, True), (210, 330, False), (390, 600, False)]


@pytest.mark.parametrize("missing, divided", [(1, False), (2, False), (3, True)])
def test_a_few_missing_answers_do_not_divide_a_gap(missing, divided):
    later = [Clip(position) for position in range(210 + 30 * missing, 600, 30)]
    expected = [(0, 210, True), (210, 300, False), (300, 600, True)] if divided else [(0, 600, True)]
    assert stretches(build_stopped("-------", extra=later)) == expected


@pytest.mark.parametrize("precision", Precision)
@pytest.mark.parametrize("seed", range(5))
def test_a_complete_analysis_has_nothing_left(precision, seed):
    positions = first_pass(1500, precision)
    names = random.Random(seed).choices("AB-----", k=len(positions))
    answered = [Clip(position, None if name == NOTHING else Match(name, name)) for position, name in zip(positions, names)]
    entries = build_entries(answered, 1500)
    assert separate_unanalyzed(entries, positions, INTERVAL_SECONDS[precision]) == entries


def test_the_second_pass_does_not_change_what_was_reached():
    first = build_stopped("AA------")
    middles = [Clip(position) for position in range(75, 225, 30)]
    assert build_stopped("AA------", extra=middles) == first
