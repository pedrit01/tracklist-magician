"""Descarga y motor simulados para probar los análisis sin red."""

import asyncio
import shutil
from pathlib import Path
from typing import Callable, Optional

from src.core.models import Match
from src.sources.downloader import SetInfo
from src.sources.links import Platform, SetLink


def make_info(external_id: str = "1", duration: float = 300, **changes) -> SetInfo:
    values = dict(platform=Platform.YOUTUBE, external_id=external_id, url=f"https://www.youtube.com/watch?v={external_id}",
                  title=f"Sesión {external_id}", channel="Canal", duration=duration,
                  description="")
    return SetInfo(**{**values, **changes})


def song(name: str) -> Match:
    return Match(artist=f"Artista {name}", title=name, track_id=name)


class FakeSource:
    """Copia un audio de prueba. Con `error`, falla; con `gate`, espera a que se abra."""

    def __init__(self, audio: Path):
        self.audio = audio
        self.error: Optional[Exception] = None
        self.gate: Optional[asyncio.Event] = None
        self.downloads: list[str] = []
        # Lo que sabe la plataforma de cada enlace, por su URL
        self.infos: dict[str, SetInfo] = {}
        self.info_error: Optional[Exception] = None

    async def fetch_info(self, link: SetLink) -> SetInfo:
        if self.error or self.info_error:
            raise self.error or self.info_error
        return self.infos[link.url]

    async def download(self, info: SetInfo, folder: Path, on_progress: Callable[[float], None]) -> Path:
        self.downloads.append(info.external_id)
        folder.mkdir(parents=True)
        target = folder / "audio.wav"
        shutil.copy(self.audio, target)
        on_progress(0.5)
        if self.gate:
            await self.gate.wait()
        if self.error:
            raise self.error
        on_progress(1)
        return target


class FakeEngine:
    """Responde con `answer(número de petición, desde 0)`, que puede lanzar un error."""

    def __init__(self, answer: Callable[[int], Optional[Match]] = lambda index: song("A")):
        self.answer = answer
        # A un motor de pago se le hace una sola petición por fragmento: así se pueden contar
        self.is_paid = True
        self.requests = 0
        # Detiene el motor al llegar a esta petición, hasta que se abra `gate`
        self.pause_at: Optional[int] = None
        self.notify_wait = True      # avisar de que espera al detenerse
        self.paused = asyncio.Event()
        self.gate = asyncio.Event()

    async def recognize(self, clip: Path, on_wait=None) -> Optional[Match]:
        assert clip.is_file()
        index, self.requests = self.requests, self.requests + 1
        if index == self.pause_at:
            if on_wait and self.notify_wait:
                on_wait(5)
            self.paused.set()
            await self.gate.wait()
        return self.answer(index)
