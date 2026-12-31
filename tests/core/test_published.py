import pytest

from src.core.published import PublishedSong, read_published

HOUR = 3600

# Formatos copiados de sesiones reales
NUMBERED = """▶️ Subscribe to my channel here: https://www.youtube.com/user/x
in this weeks mix its all about the hardstyle sounds - from the past.

🎵 Tracklist:
01. 00:00 Abyss & Judge - Hardstyle Revolution (Showtek Rmx) (2008)
02. 02:12 Brennan Heart – Faith In Your DJ (2008)
03. 04:25 Tatact – Seiv Mai Nait (2010)

#hardstyle #oldschool"""

TITLE_FIRST = """1)  A New Feeling (Let It Shine) - Gammer feat. Cat Knight
2)  Pacific Sun (Sy & Unknown remix) - Force & Styles feat. Junior 4:51
3)  Cuttin' Deep - Darren Styles (Edit) 7:16"""

PLAIN = """http://www84.zippyshare.com/v/5GeDeTZh/file.html
Synth City - Jamiro 
De La Cruz - Take me on
B-Charme - This is my world

No te olvides de dar like si te ha gustado
Suscribete si quieres estar al tanto - gracias

Tags: newstyle hardcore"""


def test_numbers_minutes_and_years():
    assert read_published(NUMBERED, HOUR) == [
        PublishedSong("Abyss & Judge", "Hardstyle Revolution (Showtek Rmx)", 0),
        PublishedSong("Brennan Heart", "Faith In Your DJ", 132),
        PublishedSong("Tatact", "Seiv Mai Nait", 265)]


def test_minutes_at_the_end():
    songs = read_published(TITLE_FIRST, HOUR)
    assert [song.position for song in songs] == [None, 291, 436]
    assert songs[1].swapped() == PublishedSong("Force & Styles feat. Junior", "Pacific Sun (Sy & Unknown remix)", 291)


def test_list_without_minutes():
    assert read_published(PLAIN, HOUR) == [
        PublishedSong("Synth City", "Jamiro"), PublishedSong("De La Cruz", "Take me on"),
        PublishedSong("B-Charme", "This is my world")]


@pytest.mark.parametrize("line, expected", [
    ("01:52 3. Nitrogen - Bad Bwoy", ("Nitrogen", "Bad Bwoy", 112)),
    ("1 01:52 Nitrogen - Bad Bwoy", ("Nitrogen", "Bad Bwoy", 112)),
    ("[00:30] A - B", ("A", "B", 30)), ("(1:03:52) 3 Ways - Real love", ("3 Ways", "Real love", 3832)),
    ("1:03:52 - 3 Ways - Real love", ("3 Ways", "Real love", 3832)),
    ("00:30 - 03:20 A - B", ("A", "B", 30)), ("#4 - A - B", ("A", "B", None)), ("12. A — B", ("A", "B", None)),
    ("2 Unlimited - No Limit", ("2 Unlimited", "No Limit", None)), ("666 - Alarma", ("666", "Alarma", None)),
    ("A - B - C", ("A", "B - C", None)), ("DJ Alex -It's time", ("DJ Alex", "It's time", None)),
    ("Dune - 1999", ("Dune", "1999", None)),
])
def test_line_formats(line, expected):
    # Entre otras dos sin minuto, para que haya lista
    songs = read_published(f"X - Y\n{line}\nZ - W", 2 * HOUR)
    assert (songs[1].artist, songs[1].title, songs[1].position) == expected


@pytest.mark.parametrize("line", ["12:30 ID - ID", "12:30 ID", "12:30 Artista - Unknown", "12:30 ???"])
def test_songs_the_author_does_not_know(line):
    songs = read_published(f"00:00 A - B\n10:00 C - D\n{line}\n20:00 E - F", HOUR)
    assert songs[2] == PublishedSong(position=750)


def test_a_heading_does_not_split_the_list():
    description = "A - B\nC - D\nE - F\n\nParte 2:\nG - H\nParte 3: DJ invitado\nI - J\n\nGracias por escuchar\nOtra - cosa"
    assert [song.title for song in read_published(description, HOUR)] == ["B", "D", "F", "H", "J"]


@pytest.mark.parametrize("description", [
    "", "Una sesión de verano", "A - B\nC - D", "Web - https://a.b\nInstagram - www.x.y\nCorreo - a@b.com\nD - E",
    "Fecha - 2016\n\n" * 2,
])
def test_descriptions_without_a_list(description):
    assert read_published(description, HOUR) == []


@pytest.mark.parametrize("description, duration", [
    ("00:00 A - B\n10:00 C - D\n70:00 E - F", HOUR),       # más allá del final
    ("10:00 A - B\n05:00 C - D\n20:00 E - F", HOUR),       # desordenados
])
def test_impossible_minutes_are_ignored(description, duration):
    songs = read_published(description, duration)
    assert [song.title for song in songs] == ["B", "D", "F"]
    assert {song.position for song in songs} == {None}


def test_strange_texts_do_not_block():
    assert read_published("- " * 50_000 + "\n" + "0:00 " * 40_000 + "\n" + "( " * 50_000, HOUR) == []
