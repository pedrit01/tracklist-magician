"""
Motor de Shazam, con ShazamIO.

Es una API no oficial y puede cambiar sin aviso. A Shazam se le envía una
huella calculada aquí, no el audio.
"""

from pathlib import Path
from typing import Any, Optional

from shazamio import Shazam
from shazamio.interfaces.client import HTTPClientInterface
from shazamio_core import SignatureError

from src.core.models import Match
from src.engines.base import EngineUnavailable
from src.engines.http import EngineHttp


class ShazamEngine:
    name = "shazam"
    is_paid = False

    def __init__(self, http: Optional[EngineHttp] = None):
        self._http = http or EngineHttp()
        self._shazam = Shazam(http_client=_SingleAttemptClient(self._http))

    async def recognize(self, clip: Path) -> Optional[Match]:
        try:
            answer = await self._shazam.recognize(str(clip))
        except SignatureError:
            raise EngineUnavailable("No se ha podido leer el fragmento de audio") from None
        return read_answer(answer)

    async def close(self) -> None:
        await self._http.close()


class _SingleAttemptClient(HTTPClientInterface):
    """Sustituye al cliente de ShazamIO, que repite hasta 20 veces por su cuenta,
    también cuando Shazam pide parar, y no dice cuánto hay que esperar."""

    def __init__(self, http: EngineHttp):
        self._http = http

    async def request(self, method: str, url: str, **options: Any) -> Any:
        return await self._http.request_json(method, url, **options)

    async def request_text(self, url: str, *, content_type: str, **options: Any) -> str:
        raise NotImplementedError("Solo se usa para las listas de éxitos")


def read_answer(answer: Any) -> Optional[Match]:
    """Canción de una respuesta de Shazam, o None si no ha reconocido nada."""
    try:
        track = answer.get("track")
        if not track:
            return None
        return Match(
            artist=track["subtitle"],
            title=track["title"],
            track_id=str(track["key"]),
            label=_read_label(track),
            isrc=track.get("isrc"),
            artwork_url=(track.get("images") or {}).get("coverart"),
            link=track.get("url"),
        )
    except (AttributeError, KeyError, TypeError):
        raise EngineUnavailable("El motor ha dado una respuesta que no se entiende") from None


def _read_label(track: dict[str, Any]) -> Optional[str]:
    for section in track.get("sections") or []:
        for item in section.get("metadata") or []:
            if item.get("title") == "Label":
                return item.get("text")
    return None
