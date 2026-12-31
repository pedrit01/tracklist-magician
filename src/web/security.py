"""
Protección de una aplicación sin login: quién puede hablar con ella.

- Un `Host` desconocido indica que otra web ha apuntado su dominio a este equipo
  (DNS rebinding).
- Un `Origin` distinto indica que la petición sale de la página de otra web.
"""

from typing import Collection, Optional
from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from src.web.errors import error_response

_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class LocalOnlyMiddleware:
    def __init__(self, app: ASGIApp, allowed_hosts: Collection[str]):
        self._app = app
        self._allowed_hosts = frozenset(allowed_hosts)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and (response := self._reject(scope)):
            await response(scope, receive, send)
        else:
            await self._app(scope, receive, send)

    def _reject(self, scope: Scope):
        headers = Headers(scope=scope)
        host = headers.get("host", "")
        if _hostname(host) not in self._allowed_hosts:
            return error_response(403, "forbidden_host",
                                  "Esta dirección no está permitida. Se configura en TLM_ALLOWED_HOSTS")
        origin = headers.get("origin")
        if scope["method"] not in _SAFE_METHODS and origin is not None and _netloc(origin) != host.lower():
            return error_response(403, "forbidden_origin", "La petición viene de otra página")
        return None


def _hostname(host: str) -> Optional[str]:
    try:
        return urlsplit(f"//{host}").hostname
    except ValueError:
        return None


def _netloc(origin: str) -> Optional[str]:
    try:
        return urlsplit(origin).netloc.lower()
    except ValueError:
        return None
