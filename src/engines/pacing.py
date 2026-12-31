"""
Ritmo de las peticiones a un motor: separación mínima, esperas y reintentos.
"""

import asyncio
import random
import time
from pathlib import Path
from typing import Awaitable, Callable, Optional

from src.core.models import Match
from src.engines.base import Engine, EngineRateLimited, EngineUnavailable

# Segundos de espera antes de cada nuevo intento, unos 5 minutos en total. Shazam puede rechazar
# durante más de 100 segundos, y rendirse antes obliga a reanudar a mano un análisis largo
RATE_LIMIT_WAITS = (5, 10, 20, 40, 80, 160)
# Un corte de red se arregla enseguida o no se arregla: no merece la pena esperar tanto
FAILURE_WAITS = (2, 4)
# Si el motor pide esperar más que esto, es mejor fallar y que el usuario reintente luego
MAX_WAIT_SECONDS = 300
# Parte aleatoria que se suma a cada espera
JITTER = 0.25

WaitListener = Callable[[float], None]


class PacedEngine:
    """Envuelve un motor para no abusar de él. Hace las peticiones de una en una."""

    def __init__(self, engine: Engine, min_interval: float,
                 clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
                 jitter: Callable[[], float] = random.random):
        self.name = engine.name
        self.is_paid = engine.is_paid
        self._engine = engine
        self._min_interval = min_interval
        self._clock = clock
        self._sleep = sleep
        self._jitter = jitter
        self._turn = asyncio.Lock()
        self._last_request: Optional[float] = None

    async def recognize(self, clip: Path, on_wait: Optional[WaitListener] = None) -> Optional[Match]:
        """Como en cualquier motor, pero repitiendo los fallos pasajeros.

        Args:
            on_wait: recibe los segundos de cada espera por exceso de peticiones.

        Raises:
            EngineError: la del último intento.
        """
        async with self._turn:
            limits = iter(RATE_LIMIT_WAITS)
            failures = iter(FAILURE_WAITS)
            while True:
                await self._keep_interval()
                try:
                    return await self._engine.recognize(clip)
                except EngineRateLimited as error:
                    wait = next(limits, None)
                    if wait is None or (error.retry_after or 0) > MAX_WAIT_SECONDS:
                        raise
                    seconds = max(self._with_jitter(wait), error.retry_after or 0)
                    if on_wait:
                        on_wait(seconds)
                    await self._sleep(seconds)
                except EngineUnavailable:
                    wait = next(failures, None)
                    if wait is None:
                        raise
                    await self._sleep(self._with_jitter(wait))

    async def close(self) -> None:
        await self._engine.close()

    async def _keep_interval(self) -> None:
        if self._last_request is not None:
            remaining = self._last_request + self._min_interval - self._clock()
            if remaining > 0:
                await self._sleep(remaining)
        self._last_request = self._clock()

    def _with_jitter(self, seconds: float) -> float:
        return seconds * (1 + JITTER * self._jitter())
