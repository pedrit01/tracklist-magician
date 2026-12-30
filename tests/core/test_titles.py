import pytest

from src.core.titles import normalize, song_key, split_version


@pytest.mark.parametrize("title, expected", [
    ("Heroes (DJ Juanma Remix)", ("Heroes", "DJ Juanma Remix")),
    ("Heroes [DJ Juanma Rmx]", ("Heroes", "DJ Juanma Rmx")),
    ("Raise Cain (Masters of Hardcore Anthem 2007)", ("Raise Cain (Masters of Hardcore Anthem 2007)", "")),
    ("Heroes (feat. Ana) [Extended Mix]", ("Heroes (feat. Ana)", "Extended Mix")),
    ("Heroes (Angerfist Remix) (2019 Remaster)", ("Heroes", "Angerfist Remix 2019 Remaster")),
    ("(Remix)", ("(Remix)", "")),
    ("Heroes ()", ("Heroes ()", "")),
    ("  Heroes  ", ("Heroes", "")),
    ("", ("", "")),
])
def test_split_version(title, expected):
    assert split_version(title) == expected


def test_a_word_that_contains_a_version_word_is_not_a_version():
    assert split_version("Tema (Mixtura)") == ("Tema (Mixtura)", "")


@pytest.mark.parametrize("text, expected", [
    ("Canción Mágica", "cancion magica"),
    ("Tha Playah & DJ Mad-Dog", "tha playah and dj mad dog"),
    ("Don’t  Stop!", "dont stop"),
    ("MØ_Łódź Straße", "mo lodz strasse"),
    ("Heroes RMX", "heroes remix"),
    ("100%", "100"),
    ('"; DROP', "drop"),
    ("Кино", "кино"),
    ("???", ""),
])
def test_normalize(text, expected):
    assert normalize(text) == expected


def test_song_key_ignores_how_it_is_written():
    assert song_key("Bossma 7", "Canción", "DJ Remix") == song_key("BOSSMA-7", "cancion", "dj rmx")


@pytest.mark.parametrize("other", [("A", "Heroes", ""), ("B", "Heroes", "Remix"), ("A", "Otra", "Remix")])
def test_song_key_tells_songs_apart(other):
    assert song_key("A", "Heroes", "Remix") != song_key(*other)


def test_titles_without_letters_are_not_the_same_song():
    assert song_key("A", "???", "") != song_key("A", "!!!", "")
    assert song_key("A", "夜", "") != song_key("A", "朝", "")
