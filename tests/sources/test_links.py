import asyncio

import pytest

from src.sources.errors import SourceError
from src.sources.links import Platform, SetLink, ShortLink, parse_link, resolve_link

YOUTUBE = SetLink(Platform.YOUTUBE, "https://www.youtube.com/watch?v=T1tcUfUhR5U")
SOUNDCLOUD = SetLink(Platform.SOUNDCLOUD, "https://soundcloud.com/canal/sesion")
MIXCLOUD = SetLink(Platform.MIXCLOUD, "https://www.mixcloud.com/canal/sesion/")


@pytest.mark.parametrize("text, expected", [
    ("https://www.youtube.com/watch?v=T1tcUfUhR5U", YOUTUBE),
    ("  http://m.youtube.com/watch?v=T1tcUfUhR5U&t=120  ", YOUTUBE),
    ("https://www.youtube.com/watch?v=T1tcUfUhR5U&list=PL123&index=4", YOUTUBE),
    ("https://youtu.be/T1tcUfUhR5U?t=120", YOUTUBE),
    ("https://www.youtube.com/live/T1tcUfUhR5U", YOUTUBE),
    ("HTTPS://WWW.YOUTUBE.COM/watch?v=T1tcUfUhR5U", YOUTUBE),
    ("https://soundcloud.com/canal/sesion?utm_source=x#t=1:00", SOUNDCLOUD),
    ("https://m.soundcloud.com/canal/sesion/", SOUNDCLOUD),
    ("https://www.mixcloud.com/canal/sesion/", MIXCLOUD),
    ("https://mixcloud.com/canal/sesion", MIXCLOUD),
    ("https://on.soundcloud.com/abc123", ShortLink("https://on.soundcloud.com/abc123")),
])
def test_supported_links(text, expected):
    assert parse_link(text) == expected


def test_special_characters_stay_inside_their_segment():
    link = parse_link("https://www.mixcloud.com/canal/sesi%C3%B3n%2F..%3Fa=b/")
    assert link.url == "https://www.mixcloud.com/canal/sesi%C3%B3n%2F..%3Fa%3Db/"


@pytest.mark.parametrize("text", [
    "", "hola", "https://", "https://ejemplo.com/sesion.mp3", "http://192.168.1.1/", "http://localhost:8001/",
    "http://[::1]/", "https://[mal/", "file:///etc/passwd", "ftp://youtube.com/watch?v=T1tcUfUhR5U",
    "https://youtube.com.ejemplo.com/watch?v=T1tcUfUhR5U", "https://ejemplo.com/youtube.com/watch?v=T1tcUfUhR5U",
    "https://noyoutube.com/watch?v=T1tcUfUhR5U", "https://youtube.com@ejemplo.com/watch?v=T1tcUfUhR5U",
    "https://usuario:clave@www.youtube.com/watch?v=T1tcUfUhR5U", "https://www.youtube.com:8080/watch?v=T1tcUfUhR5U",
    "https://www.youtube.com:mal/watch?v=T1tcUfUhR5U", "--exec=ls",
])
def test_other_sites_are_rejected(text):
    with pytest.raises(SourceError) as error:
        parse_link(text)
    assert error.value.code == "unsupported_link"


@pytest.mark.parametrize("text", [
    "https://www.youtube.com/", "https://www.youtube.com/@canal", "https://www.youtube.com/playlist?list=PL123",
    "https://www.youtube.com/watch", "https://www.youtube.com/watch?v=corto", "https://youtu.be/T1tcUfUhR5U/otro",
    "https://soundcloud.com/canal", "https://soundcloud.com/canal/sets", "https://soundcloud.com/canal/sets/lista",
    "https://soundcloud.com/canal/likes", "https://soundcloud.com/search/sounds",
    "https://soundcloud.com/canal/sesion/s-SECRETO", "https://soundcloud.com/canal/..",
    "https://www.mixcloud.com/canal/", "https://www.mixcloud.com/canal/uploads/", "https://www.mixcloud.com/live/canal/",
    "https://on.soundcloud.com/", "https://on.soundcloud.com/a/b",
])
def test_pages_that_are_not_a_set_are_rejected(text):
    with pytest.raises(SourceError) as error:
        parse_link(text)
    assert error.value.code == "not_a_set"


def test_very_long_link():
    with pytest.raises(SourceError, match="demasiado largo"):
        parse_link("https://soundcloud.com/canal/" + "a" * 3000)


# --- Enlaces cortos ----------------------------------------------------------------

def resolve(redirects, text="https://on.soundcloud.com/abc"):
    """Resuelve con redirecciones simuladas y devuelve también las URL contactadas."""
    contacted = []

    async def follow(url):
        contacted.append(url)
        return redirects.get(url)

    try:
        return asyncio.run(resolve_link(text, follow)), contacted
    except SourceError as error:
        return error, contacted


def test_short_link():
    link, contacted = resolve({"https://on.soundcloud.com/abc": "https://soundcloud.com/canal/sesion?si=1"})
    assert link == SOUNDCLOUD
    assert contacted == ["https://on.soundcloud.com/abc"]


def test_normal_link_does_not_use_the_network():
    link, contacted = resolve({}, "https://soundcloud.com/canal/sesion")
    assert link == SOUNDCLOUD
    assert contacted == []


def test_relative_redirect():
    link, _ = resolve({"https://on.soundcloud.com/abc": "/def",
                       "https://on.soundcloud.com/def": "https://soundcloud.com/canal/sesion"})
    assert link == SOUNDCLOUD


@pytest.mark.parametrize("target", ["https://ejemplo.com/", "http://127.0.0.1:8001/api/sets", "//ejemplo.com/a/b"])
def test_redirect_to_another_site_is_not_followed(target):
    error, contacted = resolve({"https://on.soundcloud.com/abc": target})
    assert error.code == "unsupported_link"
    assert contacted == ["https://on.soundcloud.com/abc"]


def test_broken_and_endless_short_links():
    error, _ = resolve({})
    assert error.code == "not_found"
    error, contacted = resolve({"https://on.soundcloud.com/abc": "https://on.soundcloud.com/abc"})
    assert error.code == "not_found"
    assert len(contacted) == 5
