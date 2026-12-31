import random
from itertools import pairwise

import pytest

from src.core.combining import combine
from src.core.merging import build_entries
from src.core.models import Clip, Confidence, EntryKind, ListStatus, Match
from src.core.published import PublishedSong, read_published

TEN_MINUTES = 600


def recognized(*names, step=30):
    """Entradas de una sesión: un fragmento cada 30 segundos, con "Artista - Título" o None."""
    clips = [Clip(step * index, name and Match(*name.split(" - ", 1), isrc="ISRC", label="Sello"))
             for index, name in enumerate(names)]
    return build_entries(clips, step * len(names))


def listing(*lines):
    return read_published("\n".join(lines), 36000)


def summary(entries):
    return [(entry.position, entry.title or "-", entry.list_status and entry.list_status.value) for entry in entries]


def test_a_single_detection_in_the_list_is_sure():
    entries = recognized("Exotica - What Is Love", "A - Uno", "A - Uno")
    result = combine(entries, listing("Exotica - What is love (chumi remix)", "A - Uno", "B - Dos"), 90)
    assert (result[0].confidence, result[0].detections) == (Confidence.SURE, 1)
    assert [entry.list_status for entry in result[:2]] == [ListStatus.LISTED] * 2


@pytest.mark.parametrize("detected, line", [
    ("Boss Ma - Cha Wi Cha", "Bossma - Chawicha"), ("Javi Boss - Jum-Rat", "Javi Boss - Jump rat"),
    ("Bombers & X - Bombing Eardrumz (feat. Ruffian)", "Bombers - Bombing Eardrumz"),
    ("Dj Ruffneck - The Stickup", "Ruffneck - The Stickup (Rewind VIP)"),
    ("Tha Playah - Weird Shit", "The Playah - Weird Shit"),
])
def test_the_same_song_written_in_another_way(detected, line):
    result = combine(recognized(detected), listing(line, "X - Otra", "Y - Más"), 30)
    assert result[0].list_status is ListStatus.LISTED
    assert result[0].match.isrc == "ISRC"


def test_another_song_by_the_same_artist_is_not_listed():
    entries = recognized("A - Uno", "B - Dos", "Javi Boss - Oye mami")
    result = combine(entries, listing("A - Uno", "B - Dos", "Javi Boss - Jump rat"), 90)
    assert summary(result)[-1] == (60, "Oye mami", "unlisted")


def test_the_artist_of_the_list_wins_when_only_the_title_matches():
    entries = recognized("A - Uno", "Craigy B - Fantasy (Radio Edit)", "Various Artists - Tres (Crazy Mix)", "D - Cuatro")
    result = combine(entries, listing("A - Uno", "Empyre - Fantasy", "Tommy - Tres", "D - Cuatro"), 120)
    fantasy, compilation = result[1:3]
    assert (fantasy.match.artist, fantasy.title, fantasy.version) == ("Empyre", "Fantasy", "")
    assert (fantasy.match.isrc, fantasy.match.label) == (None, None)
    assert (compilation.match.artist, compilation.version, compilation.match.isrc) == ("Tommy", "Crazy Mix", "ISRC")


@pytest.mark.parametrize("artist, expected", [("Da Tekno Warriors", "Da Tekno Warriors"), ("", "Da Warrior")])
def test_a_song_of_the_library_keeps_its_file(artist, expected):
    match = Match(artist, "Turntable Psycho (Mix)", library_path="Jump/psycho.mp3")
    entries = build_entries([Clip(0, Match("A", "Uno")), Clip(30, match), Clip(60, Match("B", "Dos"))], 90)
    psycho = combine(entries, listing("A - Uno", "Da Warrior - Turntable Psycho", "B - Dos"), 90)[1]
    assert (psycho.match.artist, psycho.version, psycho.match.library_path) == (expected, "Mix", "Jump/psycho.mp3")
    assert (psycho.confidence, psycho.list_status) == (Confidence.SURE, ListStatus.LISTED)


def test_a_title_out_of_place_does_not_change_the_artist():
    entries = recognized("A - Uno", "B - Dos", "C - Tres", "Otro - Final")
    result = combine(entries, listing("Z - Final", "A - Uno", "B - Dos", "C - Tres"), 120)
    assert (result[-1].match.artist, result[-1].list_status) == ("Otro", ListStatus.UNLISTED)


def test_title_first_lists():
    entries = recognized("Darren Styles - Skydivin'", "Visa - Fly Away")
    result = combine(entries, listing("Skydivin' (Vocal mix) - Darren Styles", "Fly Away - Visa", "Torn - David Pammes"), 300)
    assert [(entry.match.artist, entry.title) for entry in result if entry.match] == [
        ("Darren Styles", "Skydivin'"), ("Visa", "Fly Away"), ("David Pammes", "Torn")]


def test_missing_songs_with_their_minute():
    entries = recognized(*["A - Uno"] * 4, *[None] * 8, *["C - Tres"] * 4)
    result = combine(entries, listing("0:00 A - Uno", "3:00 B - Dos (X Remix)", "6:00 C - Tres"), 480)
    # Del tramo sin identificar, de 1:42 a 6:00, no quedan 90 segundos antes de la propuesta
    assert summary(result) == [(0, "Uno", "listed"), (180, "Dos", "proposed"), (360, "Tres", "listed")]
    proposal = result[1]
    assert (proposal.version, proposal.end, proposal.detections, proposal.confidence) == (
        "X Remix", 360, 0, Confidence.DOUBTFUL)


def test_songs_unknown_to_the_author_leave_the_gap():
    entries = recognized(*["A - Uno"] * 2, *[None] * 16, *["C - Tres"] * 2)
    result = combine(entries, listing("0:00 A - Uno", "1:00 B - Dos", "4:00 ID - ID", "9:00 C - Tres"), 600)
    assert summary(result) == [(0, "Uno", "listed"), (60, "Dos", "proposed"), (240, "-", None), (540, "Tres", "listed")]
    assert result[2].end == 540


def test_missing_songs_without_minute_share_the_space():
    entries = recognized(*["A - Uno"] * 2, *[None] * 10, *["D - Cuatro"] * 2)
    result = combine(entries, listing("Z - Cero", "A - Uno", "B - Dos", "C - Tres", "D - Cuatro", "E - Cinco"), 420)
    # Entre 0:42 y 6:00 caben dos; la primera, antes de Uno, y la última, después de Cuatro
    assert summary(result) == [
        (0, "Cero", "proposed_nearby"), (0, "Uno", "listed"), (42, "Dos", "proposed_nearby"),
        (201, "Tres", "proposed_nearby"), (360, "Cuatro", "listed"), (402, "Cinco", "proposed_nearby")]


def test_missing_songs_go_first_to_the_gaps():
    entries = recognized("A - Uno", "A - Uno", "X - Sobra", "X - Sobra", *[None] * 6, "C - Tres", "C - Tres")
    result = combine(entries, listing("A - Uno", "B - Dos", "C - Tres"), 360)
    assert summary(result) == [
        (0, "Uno", "listed"), (60, "Sobra", "unlisted"), (102, "Dos", "proposed_nearby"), (300, "Tres", "listed")]


def test_minutes_and_songs_without_them():
    result = combine(recognized("X - Nada", "X - Nada"), listing("A - Uno", "2:00 B - Dos", "C - Tres", "6:00 D - Cuatro"), 600)
    proposed = [(entry.position, entry.title) for entry in result if entry.detections == 0]
    assert proposed == [(0, "Uno"), (120, "Dos"), (240, "Tres"), (360, "Cuatro")]


# --- Cuándo no hacer caso a la lista ---------------------------------------------------------------

@pytest.mark.parametrize("lines", [
    [],
    ["X - Otra", "Y - Más", "Z - Nada"],                         # sin minutos y sin nada en común
    ["0:00 X - Otra", "1:00 Y - Más", "2:00 Z - Nada"],          # con minutos, pero de otra sesión
])
def test_a_list_that_does_not_fit_changes_nothing(lines):
    entries = recognized(*["A - Uno"] * 2, *["B - Dos"] * 2, *["C - Tres"] * 2, *[None] * 6)
    assert combine(entries, listing(*lines), 360) == entries


def test_one_match_without_minutes_only_confirms():
    entries = recognized("A - Uno", None, None, None, None, "B - Dos")
    result = combine(entries, listing("A - Uno", "X - Otra", "Y - Más"), 180)
    assert summary(result) == [(0, "Uno", "listed"), (12, "-", None), (150, "Dos", None)]
    assert result[2].confidence is Confidence.DOUBTFUL


def test_a_partial_list_flags_nothing():
    names = [f"A{index} - Canción {index}" for index in range(8)]
    result = combine(recognized(*names), listing(*names[:3]), 240)
    assert [entry.list_status for entry in result] == [ListStatus.LISTED] * 3 + [None] * 5


# --- Propiedades -----------------------------------------------------------------------------------

@pytest.mark.parametrize("seed", range(150))
def test_always_in_order_and_without_overlaps(seed):
    dice = random.Random(seed)
    songs = [f"A{index} - T{index}{index}{index}" for index in range(12)]
    played = [dice.choice([None, *songs]) for _ in range(40) for _ in range(1)]
    played = [name for name in played for _ in range(dice.choice([1, 1, 3]))]
    duration = 30 * len(played)
    chosen = sorted(dice.sample(range(12), 8))
    stamps = sorted(dice.sample(range(0, duration), 8))
    published = [PublishedSong(*songs[index].split(" - "), stamp if dice.random() < dice.choice([0, 0.5, 1]) else None)
                 for index, stamp in zip(chosen, stamps)]
    entries = recognized(*played)
    result = combine(entries, published, duration)

    assert all(0 <= entry.position <= entry.end <= duration for entry in result)
    assert all(before.end <= after.position for before, after in pairwise(result))
    detections = lambda items: sum(entry.detections for entry in items)
    assert detections(result) == detections(entries)      # no se pierde nada de lo reconocido
    gaps = [entry for entry in result if entry.kind is EntryKind.UNIDENTIFIED]
    assert all(gap.end - gap.position >= 90 and gap.list_status is None for gap in gaps)
