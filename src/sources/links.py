"""
Enlaces admitidos: una sesión concreta de YouTube, SoundCloud o Mixcloud.

yt-dlp acepta miles de sitios y cualquier URL directa, así que un enlace sin
filtrar serviría para llegar a la red local. De aquí solo salen direcciones
construidas por nosotros, con un dominio de la lista.
"""

import asyncio
import http.client
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Awaitable, Callable, Optional
from urllib.parse import SplitResult, parse_qs, quote, unquote, urljoin, urlsplit

from src.core.times import format_time
from src.sources.errors import SourceError

MAX_LINK_LENGTH = 2000
MAX_REDIRECTS = 5
REDIRECT_TIMEOUT_SECONDS = 10


class Platform(StrEnum):
    YOUTUBE = "youtube"
    SOUNDCLOUD = "soundcloud"
    MIXCLOUD = "mixcloud"


@dataclass(frozen=True)
class SetLink:
    platform: Platform
    url: str


@dataclass(frozen=True)
class ShortLink:
    """Enlace corto de SoundCloud: hay que seguirlo para saber a dónde lleva."""

    url: str


# Dirección a la que redirige una URL, o None si no redirige
FollowRedirect = Callable[[str], Awaitable[Optional[str]]]

_YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}
_YOUTUBE_SHORT_HOST = "youtu.be"
_SOUNDCLOUD_HOSTS = {"soundcloud.com", "www.soundcloud.com", "m.soundcloud.com"}
_SOUNDCLOUD_SHORT_HOST = "on.soundcloud.com"
_MIXCLOUD_HOSTS = {"mixcloud.com", "www.mixcloud.com", "m.mixcloud.com"}

_YOUTUBE_ID = re.compile(r"[A-Za-z0-9_-]{11}")
_SHORT_CODE = re.compile(r"[A-Za-z0-9]+")

# Páginas que tienen la forma /algo/algo pero no son una sesión
_SOUNDCLOUD_SITE_PAGES = {"discover", "search", "you", "charts", "stream", "upload", "pages", "settings"}
_SOUNDCLOUD_PROFILE_PAGES = {"sets", "tracks", "albums", "reposts", "likes", "followers", "following",
                             "popular-tracks", "comments", "spotlight"}
_MIXCLOUD_SITE_PAGES = {"discover", "search", "live", "upload", "settings", "genres", "categories"}
_MIXCLOUD_PROFILE_PAGES = {"uploads", "favorites", "listens", "playlists", "followers", "following",
                           "stream", "posts", "select"}


def parse_link(text: str) -> SetLink | ShortLink:
    """Comprueba un enlace y lo escribe en su forma canónica, sin usar la red.

    Raises:
        SourceError: no es de una plataforma admitida o no es una sola sesión.
    """
    parts = _split(text.strip())
    host = parts.hostname
    if host == _YOUTUBE_SHORT_HOST or host in _YOUTUBE_HOSTS:
        return _parse_youtube(parts)
    if host == _SOUNDCLOUD_SHORT_HOST:
        return _parse_soundcloud_short(parts)
    if host in _SOUNDCLOUD_HOSTS:
        return _parse_profile_page(parts, Platform.SOUNDCLOUD, _SOUNDCLOUD_SITE_PAGES, _SOUNDCLOUD_PROFILE_PAGES)
    if host in _MIXCLOUD_HOSTS:
        return _parse_profile_page(parts, Platform.MIXCLOUD, _MIXCLOUD_SITE_PAGES, _MIXCLOUD_PROFILE_PAGES)
    raise _unsupported()


async def resolve_link(text: str, follow: Optional[FollowRedirect] = None) -> SetLink:
    """Como `parse_link`, pero siguiendo los enlaces cortos.

    Cada salto se comprueba antes de contactar con su servidor.
    """
    follow = follow or follow_redirect
    link = parse_link(text)
    for _ in range(MAX_REDIRECTS):
        if isinstance(link, SetLink):
            return link
        target = await follow(link.url)
        if target is None:
            raise SourceError("not_found", "El enlace corto no lleva a ninguna sesión")
        link = parse_link(urljoin(link.url, target))
    if isinstance(link, SetLink):
        return link
    raise SourceError("not_found", "El enlace corto redirige demasiadas veces")


def link_at(platform: Platform, url: str, position: int) -> str:
    """Enlace a la sesión en un segundo concreto. Mixcloud no lo permite: va al principio."""
    if platform is Platform.YOUTUBE:
        return f"{url}&t={position}s"
    if platform is Platform.SOUNDCLOUD:
        return f"{url}#t={format_time(position)}"
    return url


async def follow_redirect(url: str) -> Optional[str]:
    return await asyncio.to_thread(_read_location, url)


def _read_location(url: str) -> Optional[str]:
    parts = urlsplit(url)
    connection = http.client.HTTPSConnection(parts.hostname, timeout=REDIRECT_TIMEOUT_SECONDS)
    try:
        connection.request("GET", parts.path, headers={"User-Agent": "Mozilla/5.0"})
        response = connection.getresponse()
        return response.getheader("Location") if 300 <= response.status < 400 else None
    except (OSError, http.client.HTTPException) as error:
        raise SourceError("unreachable", "No se ha podido abrir el enlace corto. Inténtalo de nuevo") from error
    finally:
        connection.close()


def _split(text: str) -> SplitResult:
    if len(text) > MAX_LINK_LENGTH:
        raise SourceError("invalid_link", "El enlace es demasiado largo")
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError:
        raise _unsupported() from None
    has_credentials = parts.username is not None or parts.password is not None
    if parts.scheme not in ("http", "https") or has_credentials or port not in (None, 80, 443):
        raise _unsupported()
    return parts


def _parse_youtube(parts: SplitResult) -> SetLink:
    segments = _segments(parts)
    if parts.hostname == _YOUTUBE_SHORT_HOST:
        video_id = segments[0] if len(segments) == 1 else ""
    elif segments == ["watch"]:
        video_id = parse_qs(parts.query).get("v", [""])[0]
    elif len(segments) == 2 and segments[0] in ("live", "embed", "shorts"):
        video_id = segments[1]
    else:
        video_id = ""
    if not _YOUTUBE_ID.fullmatch(video_id):
        raise _not_a_single_set()
    return SetLink(Platform.YOUTUBE, f"https://www.youtube.com/watch?v={video_id}")


def _parse_soundcloud_short(parts: SplitResult) -> ShortLink:
    segments = _segments(parts)
    if len(segments) != 1 or not _SHORT_CODE.fullmatch(segments[0]):
        raise _not_a_single_set()
    return ShortLink(f"https://{_SOUNDCLOUD_SHORT_HOST}/{segments[0]}")


def _parse_profile_page(parts: SplitResult, platform: Platform, site_pages: set[str],
                        profile_pages: set[str]) -> SetLink:
    """SoundCloud y Mixcloud: /canal/sesion."""
    segments = _segments(parts)
    # Con un tercer elemento es otra página, o el enlace secreto de una pista privada
    if len(segments) != 2 or segments[0].lower() in site_pages or segments[1].lower() in profile_pages:
        raise _not_a_single_set()
    channel, name = (quote(segment, safe="") for segment in segments)
    if platform is Platform.MIXCLOUD:
        return SetLink(platform, f"https://www.mixcloud.com/{channel}/{name}/")
    return SetLink(platform, f"https://soundcloud.com/{channel}/{name}")


def _segments(parts: SplitResult) -> list[str]:
    segments = [unquote(segment) for segment in parts.path.split("/") if segment]
    if any(segment in (".", "..") for segment in segments):
        raise _not_a_single_set()
    return segments


def _unsupported() -> SourceError:
    return SourceError("unsupported_link", "Solo se admiten enlaces de YouTube, SoundCloud y Mixcloud")


def _not_a_single_set() -> SourceError:
    return SourceError("not_a_set", "Pega el enlace de una sesión concreta, no el de un canal o una lista")
