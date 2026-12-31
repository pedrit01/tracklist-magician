"""
La aplicación real con descarga y motor simulados, para probar la interfaz.

    python -m tests.e2e.server

El motor se controla con POST /api/e2e/engine?mode=fast|slow|limited|stops (el último
responde a unos cuantos fragmentos y después limita las peticiones), y lo que tarda en
indexarse cada canción con POST /api/e2e/library?seconds=1.
"""

import asyncio
import subprocess
import tempfile
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.routing import APIRoute

from src.core.merging import build_entries, separate_unanalyzed
from src.core.models import Clip, Match
from src.core.sampling import Precision
from src.engines.base import EngineRateLimited
from src.sources.errors import SourceError
from src.sources.links import Platform
from src.web import jobs, library, library_search
from src.web.app import create_app
from src.web.settings import Settings
from src.web.store import JobStatus
from tests.web.fakes import (FakeIndex, FakeSource, convert_fake, make_info, read_fake_details, write_fake_clip)

DURATION = 600
# Fragmentos a los que responde el motor en el modo `stops`, de 20
ANSWERS_BEFORE_STOPPING = 8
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

# Tal como la ve el usuario
MUSIC_DIR = "/Volumes/MI_DISCO/Musica"
OWNED = "Cantaos/Sylver/07.Sylver - Forgiven.flac"
MUSIC = {
    OWNED: "245|Sylver|Forgiven",
    **{f"Recopilatorios/Disco {number}/{number:02} - Tema.mp3": f"200|Artista {number}|Tema" for number in range(1, 12)},
    "Recopilatorios/Disco 1/Mezcla completa.mp3": "4400|Varios|Mezcla",
    "Recopilatorios/Descargas/Un archivo con un nombre muy largo que se ha quedado a medias al descargarlo.mp3": "roto",
    "Samples/Bombo.wav": "1||",
}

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
        if self.mode == "limited" or (self.mode == "stops" and self.requests == ANSWERS_BEFORE_STOPPING):
            raise EngineRateLimited("Demasiadas peticiones")
        await asyncio.sleep(1.5 if self.mode == "slow" else 0.02)
        self.requests += 1
        # La segunda pasada no encuentra nada: los huecos siguen siendo huecos
        first_pass_ended = self.requests > DURATION // 30
        return None if first_pass_ended else SONGS[(self.requests // 4) % len(SONGS)]


class ScriptedIndex(FakeIndex):
    seconds = 0.0       # lo que tarda cada canción

    async def _pause(self, moment: str) -> None:
        await asyncio.sleep(self.seconds)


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
    """Un archivo con de todo: 31 sesiones, una que se quedó a medias, otra que no empezó y un tracklist largo."""
    for index in range(28):
        _add(store, f"relleno{index:04}", [SONGS[index % 3]] * 2, title=f"Sesión de relleno {index + 1}")
    _add_stopped(store)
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


def _add_stopped(store) -> None:
    """Va por el minuto 20 de una hora."""
    stored = store.add_set(make_info("parada00001", 3600, title="Una sesión que se quedó a medias"))
    job = store.add_job(stored.id, "shazam", Precision.NORMAL)
    store.set_clips_total(job.id, 120)
    clips = [Clip(30 * index, SONGS[index // 6]) for index in range(40)]
    for clip in clips:
        store.save_clip(job.id, clip)
    entries = build_entries(clips, stored.info.duration)
    store.save_progress(job.id, separate_unanalyzed(entries, [clip.position for clip in clips], 30))
    store.stop_job(job.id, JobStatus.FAILED, "engine_limited",
                   "El motor está limitando las peticiones. Reinténtalo más tarde: se conserva lo ya reconocido")


def add_music(folder: Path) -> None:
    for name, content in MUSIC.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


def create(folder: Path) -> FastAPI:
    # Ni el motor ni el índice simulados escuchan el audio
    jobs.extract_clip = library_search.extract_clip = write_fake_clip
    jobs.has_sound = library_search.has_sound = lambda clip: True
    library.read_details, library.convert = read_fake_details, convert_fake
    host_root = folder / "host"
    add_music(host_root / MUSIC_DIR.lstrip("/"))
    audio = folder / "audio.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=8000:cl=mono", "-t", str(DURATION),
                    str(audio)], check=True)
    engine, index = ScriptedEngine(), ScriptedIndex()
    # Suena entre los minutos 2 y 4, si el usuario ha indexado su música
    index.sounds = {(position, 1.0): [(Path(OWNED).name, 0.4, position)] for position in range(120, 241, 30)}
    settings = Settings(data_dir=folder / "data", static_dir=Path("frontend/dist"), host_root=host_root,
                        music_dir=MUSIC_DIR, music_exclude="Samples")
    app = create_app(settings, ScriptedSource(audio), {"shazam": engine}, index)

    async def control(mode: str) -> str:
        engine.mode = mode
        engine.requests = 0
        return mode

    async def control_index(seconds: float) -> None:
        index.seconds = seconds

    async def fill() -> None:
        add_examples(app.state.services.store)

    # Delante, porque la interfaz responde a cualquier otra ruta
    app.router.routes[:0] = [APIRoute("/api/e2e/engine", control, methods=["POST"]),
                             APIRoute("/api/e2e/library", control_index, methods=["POST"]),
                             APIRoute("/api/e2e/fill", fill, methods=["POST"])]
    return app


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as name:
        uvicorn.run(create(Path(name)), host="0.0.0.0", port=8001, log_level="warning", timeout_graceful_shutdown=2)
