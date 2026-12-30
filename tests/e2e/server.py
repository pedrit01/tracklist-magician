"""
La aplicación real con descarga y motor simulados, para probar la interfaz.

    python -m tests.e2e.server

El motor se controla con POST /api/e2e/engine?mode=fast|slow|limited.
"""

import asyncio
import subprocess
import tempfile
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.routing import APIRoute

from src.core.merging import build_entries
from src.core.models import Clip, Match
from src.core.sampling import Precision
from src.engines.base import EngineRateLimited
from src.sources.errors import SourceError
from src.sources.links import Platform
from src.web import jobs
from src.web.app import create_app
from src.web.settings import Settings
from src.web.store import JobStatus
from tests.web.fakes import FakeSource, make_info

DURATION = 600
SONGS = [
    Match("Bossma 7", "Heroes (DJ Juanma Remix)", "1", label="Masters of Hardcore", isrc="NLA100700001"),
    Match("Angerfist", "Raise Cain (Masters of Hardcore Anthem 2007)", "2", label="Masters of Hardcore"),
    Match("Miss K8", "Magnet", "3", isrc="NLA101400002"),
    None,
    Match("Tha Playah", "Weird Shit", "4"),
    Match("Neophyte & Evil Activities", "One of These Days (Extended Mix)", "5", label="Rotterdam Records"),
    Match("Endymion", "Payback", "6"),
    Match("Ñu", "Canción Mágica", "7"),
]


# Sin "Magnet", que se reconoce, y con una que no se reconoce
PUBLISHED = """Tracklist:
Bossma 7 - Heroes
Angerfist - Raise Cain
DJ Invitado - Inédita
Tha Playah - Weird Shit"""


class ScriptedEngine:
    is_paid = True      # una petición por fragmento: el guion las cuenta

    def __init__(self):
        self.mode = "fast"
        self.requests = 0

    async def recognize(self, clip: Path, on_wait=None) -> Match | None:
        if self.mode == "limited":
            raise EngineRateLimited("Demasiadas peticiones")
        await asyncio.sleep(1.5 if self.mode == "slow" else 0.02)
        self.requests += 1
        # La segunda pasada no encuentra nada: los huecos siguen siendo huecos
        first_pass_ended = self.requests > DURATION // 30
        return None if first_pass_ended else SONGS[(self.requests // 4) % len(SONGS)]


class ScriptedSource(FakeSource):
    async def fetch_info(self, link):
        await asyncio.sleep(0.2)
        external_id = link.url.split("=")[-1]
        if external_id.startswith("private"):
            raise SourceError("private", "La sesión es privada")
        description = PUBLISHED if external_id.startswith("lista") else ""
        return make_info(external_id, DURATION, description=description, title=f"Thunderdome 2019: la noche {external_id}",
                         channel="Thunderdome")


def add_examples(store) -> None:
    """Un archivo con de todo: 30 sesiones, una fallida y un tracklist largo."""
    for index in range(28):
        _add(store, f"relleno{index:04}", [SONGS[index % 3]] * 2, title=f"Sesión de relleno {index + 1}")
    failed = store.add_set(make_info("fallida0001", 3600, title="Una sesión que no se pudo descargar"))
    job = store.add_job(failed.id, "shazam", Precision.NORMAL)
    store.stop_job(job.id, JobStatus.FAILED, "downloader_outdated", "La plataforma ha cambiado. Actualiza la aplicación")
    sequence = [0] * 5 + [1] * 4 + [2] + [3] * 6 + [4] * 6 + [5] * 5 + [3] * 4 + [6] + [7] * 5 + [0] * 3
    _add(store, "ejemplo0001", [SONGS[index] for index in sequence], platform=Platform.SOUNDCLOUD,
         url="https://soundcloud.com/thunderdome/defqon", title="Angerfist @ Defqon.1 Weekend Festival 2019 | RED",
         channel="Q-dance")


def _add(store, external_id: str, matches: list[Match | None], **changes) -> None:
    duration = 60 * len(matches) + 12
    stored = store.add_set(make_info(external_id, duration, **changes))
    job = store.add_job(stored.id, "shazam", Precision.NORMAL)
    store.complete_job(job.id, build_entries([Clip(60 * index, match) for index, match in enumerate(matches)], duration))


async def write_fake_clip(audio: Path, position: int, target: Path, speed: float) -> None:
    target.write_bytes(b"clip")


def create(folder: Path) -> FastAPI:
    jobs.extract_clip = write_fake_clip    # el motor simulado no escucha el audio
    audio = folder / "audio.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=8000:cl=mono", "-t", str(DURATION),
                    str(audio)], check=True)
    engine = ScriptedEngine()
    settings = Settings(data_dir=folder / "data", static_dir=Path("frontend/dist"))
    app = create_app(settings, ScriptedSource(audio), {"shazam": engine})

    async def control(mode: str) -> str:
        engine.mode = mode
        engine.requests = 0
        return mode

    async def fill() -> None:
        add_examples(app.state.services.store)

    # Delante, porque la interfaz responde a cualquier otra ruta
    app.router.routes[:0] = [APIRoute("/api/e2e/engine", control, methods=["POST"]),
                             APIRoute("/api/e2e/fill", fill, methods=["POST"])]
    return app


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as name:
        uvicorn.run(create(Path(name)), host="0.0.0.0", port=8001, log_level="warning", timeout_graceful_shutdown=2)
