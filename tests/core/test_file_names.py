import unicodedata

import pytest

from src.core.file_names import read_song_name


@pytest.mark.parametrize("file_name, expected", [
    ("Sylver - Forgiven.mp3", ("Sylver", "Forgiven")),
    ("01 - Madelyne - Beautiful Child (Milk Inc. Radio mix).flac",
     ("Madelyne", "Beautiful Child (Milk Inc. Radio mix)")),
    ("1-02 - Impulse Factory - Electrica Hardcore.mp3", ("Impulse Factory", "Electrica Hardcore")),
    ("(NR012) Fran Guzman & Javi Molina - Da Zorrer.mp3", ("Fran Guzman & Javi Molina", "Da Zorrer")),
    ("[lim_026]_prism_-_b2_-_edge_of_heaven_(regi's_instrumental_mix)-2003.mp3",
     ("prism", "edge of heaven (regi's instrumental mix)")),
    ("03-angerfist_ft._predator_-_187.mp3", ("angerfist ft. predator", "187")),
    ("01-va_-_dirty_bastard_02_mix.mp3", ("", "dirty bastard 02 mix")),
    ("02 Take U Back.mp3", ("", "Take U Back")),
    ("B.In By Pass.wav", ("", "In By Pass")),
    ("187.mp3", ("", "187")),
    # Guion largo, y la marca invisible que le pone Discogs
    ("Hector Alias – Don't Wanna Be Alone.wav", ("Hector Alias", "Don't Wanna Be Alone")),
    ("Lash \u200e– It's Over Now.mp3", ("Lash", "It's Over Now")),
    ("Dr. Madness \u200e- Savage Man.mp3", ("Dr. Madness", "Savage Man")),
    # Calidad del archivo
    ("BossMa - Chawicha -320.mp3", ("BossMa", "Chawicha")),
    ("Angerfist - Sky (WEB).flac", ("Angerfist", "Sky")),
    ("Charlotte - The Web.mp3", ("Charlotte", "The Web")),
    # Año
    ("DJ Oskar ft Lucy - All I Want (2008).mp3", ("DJ Oskar ft Lucy", "All I Want")),
    ("DHT - Total Eclipse Of The Heart (Jump Mix) [2001].mp3", ("DHT", "Total Eclipse Of The Heart (Jump Mix)")),
    ("Charli XCX - 1999.mp3", ("Charli XCX", "1999")),
    # Números y signos que son del nombre
    ("3 Styles - It's Not Over.mp3", ("3 Styles", "It's Not Over")),
    ("D.W.X. - Foo.mp3", ("D.W.X.", "Foo")),
    ("A-Ha - Take On Me.mp3", ("A-Ha", "Take On Me")),
    ("K-TRAXX - Hardventure   technoboy remix.wav", ("K-TRAXX", "Hardventure technoboy remix")),
])
def test_without_tags_the_name_comes_from_the_file(file_name, expected):
    assert read_song_name(file_name) == expected


@pytest.mark.parametrize("file_name, artist, title, expected", [
    ("107-djd-unnamed-dgn.mp3", "Unknown artist", "Track 7", ("djd", "unnamed")),
    ("Exotica - Raving.mp3", "", "Raving", ("Exotica", "Raving")),
    ("Exotica - Raving.mp3", "Exotica", "", ("Exotica", "Raving")),
    ("Exotica - Raving.mp3", "Varios Artistas", "Raving", ("Exotica", "Raving")),
    # Notas de mezcla del usuario
    ("3 Styles - It's Not Over (Hardcore Mix) .mp3", "3 Styles", "2-4t-5-3t-1.8-2t-4bf",
     ("3 Styles", "It's Not Over (Hardcore Mix)")),
    ("Raul Soto - Fix Me.mp3", "4-4C-2-4C-(4)", "Raul Soto - Fix Me", ("Raul Soto", "Fix Me")),
])
def test_filler_tags_are_replaced(file_name, artist, title, expected):
    assert read_song_name(file_name, artist, title) == expected


@pytest.mark.parametrize("file_name, artist, title, expected", [
    ("07.Sylver - Forgiven.flac", "Milk Inc.", "Promise (DJ Philip Mix)", ("Sylver", "Forgiven")),
    ("08.Bounce - Why.flac", "Sylver", "Forgiven (Original Extended)", ("Bounce", "Why")),
])
def test_the_file_name_wins_when_the_tags_are_of_another_song(file_name, artist, title, expected):
    assert read_song_name(file_name, artist, title) == expected


@pytest.mark.parametrize("file_name, artist, title", [
    ("mika-p.flac", "Mika-P", "My Night (Original Mix)"),            # el archivo no dice el título
    ("Thunderdome III CD 2 TRACK 18.mp3", "Anime", "So Cold"),
    ("02-dione_-_thunderstruck.mp3", "Dione", "Thunterstruck"),      # el mismo título, mal escrito
    ("DJ MISTERY - PUNAMI 2006.mp3", "Dj Mystery", "Punani (Original Mix)"),
    ("04. Raul Soto - Fantasy Vol.5 - Heaven.flac", "Raul Soto", "Fantasy Vol.5 - Heaven"),
    ("187.mp3", "Angerfist", "187"),
])
def test_good_tags_are_kept(file_name, artist, title):
    assert read_song_name(file_name, artist, title) == (artist, title)


@pytest.mark.parametrize("file_name, artist, title, expected", [
    ("(NR013) Javi Molina - G.O.D.mp3", "Javi Molina", "Javi Molina - G.O.D", ("Javi Molina", "G.O.D")),
    ("BANDIDO - I DROVE ALL NITE [R8UeHxYlyjQ].mp3", "temazos remember DJFEDE", "BANDIDO - I DROVE ALL NITE",
     ("BANDIDO", "I DROVE ALL NITE")),
    ("B1.Rapid Beat.wav", "", "B1 - DJ PILDO - RAPID BEAT", ("DJ PILDO", "RAPID BEAT")),
    ("DJ Tronic - Fight Music.mp3", "DJ Tronic", "A2 - Fight Music", ("DJ Tronic", "Fight Music")),
    ("Da Tekno Warriors - Are You Serious.mp3", "", "10. Da Tekno Warriors – Are You Serious",
     ("Da Tekno Warriors", "Are You Serious")),
])
def test_a_title_with_the_artist_or_the_side_is_split(file_name, artist, title, expected):
    assert read_song_name(file_name, artist, title) == expected


@pytest.mark.parametrize("file_name, artist, title, expected", [
    ("01 - Madelyne - Beautiful Child (Milk Inc. Radio mix).flac", "Madelyne", "Beautiful Child",
     ("Madelyne", "Beautiful Child (Milk Inc. Radio mix)")),
    # Etiqueta cortada a 30 letras, y a mitad de palabra
    ("Exotica - What Is Love (Chumi DJ & Diyo Remix).mp3", "(2) Exotica - What Is Love (Ch",
     "(2) Exotica - What Is Love (Ch", ("Exotica", "What Is Love (Chumi DJ & Diyo Remix)")),
    ("dr madness - pump this party.wav", "", "dr madness - pump this part", ("dr madness", "pump this party")),
])
def test_the_file_name_completes_a_shorter_title(file_name, artist, title, expected):
    assert read_song_name(file_name, artist, title) == expected


def test_details_of_the_tags_are_cleaned():
    assert read_song_name("It's Time.mp3", "DJ Alex (5);Chumi  DJ", "It's Time.mp3") == ("DJ Alex, Chumi DJ", "It's Time")


def test_accents_written_apart_from_their_letter():
    """Así guarda macOS algunos nombres."""
    apart = unicodedata.normalize("NFD", "Álvaro Muñoz - Canción.mp3")
    assert read_song_name(apart) == ("Álvaro Muñoz", "Canción")
