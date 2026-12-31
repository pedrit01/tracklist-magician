import pytest

from src.core.titles import is_dj_set, artist_names, normalize, song_key, split_version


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


@pytest.mark.parametrize("title, expected", [
    ("Delilah (pull me out of this) [Mixed]", ("Delilah (pull me out of this)", "")),
    ("Heroes (DJ Juanma Remix) (Mixed)", ("Heroes", "DJ Juanma Remix")),
    ("Mixed", ("Mixed", "")), ("[Mixed]", ("[Mixed]", "")), ("Uno (Mixed Feelings)", ("Uno (Mixed Feelings)", "")),
])
def test_mixed_mark_is_dropped(title, expected):
    assert split_version(title) == expected


@pytest.mark.parametrize("artist, names", [
    ("Fred again.. & Delilah Montagu", {"fred again", "delilah montagu"}),
    ("A, B feat. C vs D x E", {"a", "b", "c", "d", "e"}), ("Max Andersen", {"max andersen"}), ("", set())])
def test_artist_names(artist, names):
    assert artist_names(artist) == names


@pytest.mark.parametrize("artist, title", [
    ("B-GORMOR", "B-GORMOR SET VULKAN X MR"),
    ("FRAGO RAVES", "SESION GRANADA HUGO_RIBEIRO_04"), ("Dj Alex", "Sesión Newstyle Vol. 3"),
    ("DJ CHIPI", "KORRUN B2B CHIPI // FLOW PUB UNDERGROUND"),
    ("Technoboy", "Defqon.1 2003 (Liveset)"), ("Alguien", "Verano (DJ Set)"), ("Hard Podcast", "Episodio 12"),
    ("DJ Tedu", "Hits Mix 02.11 (Continuous Eurotrance & Progressive Classics Megamix)"),
])
def test_sets_of_other_djs(artist, title):
    assert is_dj_set(artist, title)


@pytest.mark.parametrize("artist, title", [
    ("Quevedo", "Bzrp Music Sessions, Vol. 52"), ("Robyn", "Set Me Free"), ("", "Set It Off"),
    ("X-Session", "The Sound (Milk Inc Remix)"), ("B2", "Reset"), ("Showtek", "Loco"), ("Sunset", "Sunset"),
    ("Miss K8", "Obsesion"),
])
def test_songs_that_are_not_sets(artist, title):
    assert not is_dj_set(artist, title)
