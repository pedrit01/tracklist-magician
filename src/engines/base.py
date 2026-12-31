"""
Lo que comparten todos los motores de reconocimiento.

Un motor devuelve None cuando no reconoce el fragmento. Si no ha podido
consultarlo lanza una excepción: son dos cosas distintas.
"""

from pathlib import Path
from typing import Optional, Protocol

from src.core.models import Match


class EngineError(Exception):
    """El motor no ha podido responder. El mensaje es para el usuario."""


class EngineUnavailable(EngineError):
    """Fallo de red, del servicio o de la respuesta. Puede arreglarse al repetir."""


class EngineRateLimited(EngineError):
    """El motor pide menos peticiones."""

    def __init__(self, message: str, retry_after: Optional[float] = None):
        super().__init__(message)
        self.retry_after = retry_after   # segundos que pide esperar, si los indica


class EngineAuthError(EngineError):
    """La clave no es válida. Repetir no sirve de nada."""


class Engine(Protocol):
    name: str
    is_paid: bool

    async def recognize(self, clip: Path) -> Optional[Match]:
        """Canción que suena en un fragmento WAV, o None si no la reconoce."""

    async def close(self) -> None:
        """Cierra las conexiones abiertas."""
