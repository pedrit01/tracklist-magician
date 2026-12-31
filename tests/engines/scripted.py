"""Motor con guion: devuelve o lanza, en orden, lo que se le indique."""

from pathlib import Path
from typing import Iterable, Optional

from src.core.models import Match


class ScriptedEngine:
    name = "scripted"
    is_paid = False

    def __init__(self, script: Iterable[Match | Exception | None]):
        self._script = iter(script)
        self.clips: list[Path] = []
        self.closed = False

    async def recognize(self, clip: Path) -> Optional[Match]:
        self.clips.append(clip)
        step = next(self._script)
        if isinstance(step, Exception):
            raise step
        return step

    async def close(self) -> None:
        self.closed = True
