"""
Peticiones a los motores: una sola vez y con los fallos traducidos.

No reintenta, porque quien decide cuándo repetir es `pacing`.
"""

import json
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any, Optional

import aiohttp

from src.engines.base import EngineRateLimited, EngineUnavailable

TIMEOUT_SECONDS = 20


class EngineHttp:
    def __init__(self) -> None:
        self._session: Optional[aiohttp.ClientSession] = None

    async def request_json(self, method: str, url: str, **options: Any) -> Any:
        """Respuesta JSON de una petición.

        Raises:
            EngineRateLimited: el servicio responde 429.
            EngineUnavailable: cualquier otro fallo.
        """
        if self._session is None:
            self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=TIMEOUT_SECONDS))
        try:
            async with self._session.request(method, url, **options) as response:
                if response.status == 429:
                    raise EngineRateLimited("El motor está limitando las peticiones",
                                            read_retry_after(response.headers.get("Retry-After")))
                if response.status != 200:
                    raise EngineUnavailable(f"El motor ha respondido con un error ({response.status})")
                return json.loads(await response.read())
        # `from None`: la causa puede llevar la dirección o los datos de la petición
        except (aiohttp.ClientError, TimeoutError):
            raise EngineUnavailable("No se ha podido conectar con el motor") from None
        except ValueError:
            raise EngineUnavailable("El motor ha dado una respuesta que no se entiende") from None

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None


def read_retry_after(value: Optional[str]) -> Optional[float]:
    """Segundos de una cabecera Retry-After, que puede traer un número o una fecha."""
    if value is None:
        return None
    if value.strip().isdecimal():
        return float(value)
    try:
        moment = parsedate_to_datetime(value)
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return max((moment - datetime.now(UTC)).total_seconds(), 0.0)
