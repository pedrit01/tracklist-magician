"""Descarga, motor y biblioteca simulados para probar los análisis sin red ni música."""

import asyncio
import shutil
from pathlib import Path
from typing import Callable, Collection, Mapping, Optional

from src.core.library_runs import CLEAR_SCORE, Hit
from src.core.models import Match
from src.library.files import AudioDetails, AudioFile
from src.sources.downloader import SetInfo
from src.sources.links import Platform, SetLink
from src.web.library_files import Changes, FileStatus, LibraryFiles


# Parecido de un fragmento que por sí solo no basta para reconocer una canción
WEAK_SCORE = CLEAR_SCORE - 0.05


async def write_fake_clip(audio: Path, position: int, target: Path, speed: float = 1.0) -> None:
    """Lo que esperan el motor y el índice simulados en lugar del audio de un fragmento."""
    assert audio.is_file()
    target.write_text(f"{position} {speed}")


async def read_fake_details(path: Path) -> AudioDetails:
    """El contenido de cada archivo es "duración|artista|título". Con "dañado" delante solo se puede convertir."""
    content = path.read_text() if path.is_file() else ""
    if "|" not in content or content.startswith("dañado"):
        return AudioDetails(None)
    duration, artist, title = content.split("|")
    return AudioDetails(float(duration), artist, title)


async def convert_fake(path: Path, target: Path) -> bool:
    if not path.is_file() or "|" not in path.read_text():
        return False
    target.write_text(path.read_text().removeprefix("dañado"))
    return True


def make_info(external_id: str = "1", duration: float = 300, **changes) -> SetInfo:
    values = dict(platform=Platform.YOUTUBE, external_id=external_id, url=f"https://www.youtube.com/watch?v={external_id}",
                  title=f"Sesión {external_id}", channel="Canal", duration=duration,
                  description="")
    return SetInfo(**{**values, **changes})


def song(name: str) -> Match:
    return Match(artist=f"Artista {name}", title=name, track_id=name)


def add_library_song(files: LibraryFiles, index: "FakeIndex", path: str, artist: str = "", title: str = "") -> None:
    """Pone una canción en la biblioteca, ya indexada."""
    files.apply(Changes(removed=[], added=[AudioFile(path, size=1, modified=1)]))
    file_id = max(files.pending(after=0, limit=1000))
    files.save_tags({file_id: AudioDetails(300, artist, title)})
    files.set_status([file_id], FileStatus.INDEXED)
    index.songs[file_id] = Path(path).name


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


class FakeIndex:
    """Índice de la biblioteca en memoria.

    Un fragmento se parece a los archivos que diga `sounds`: {(posición, velocidad): [(archivo, puntuación, segundo)]}.
    """

    def __init__(self):
        self.songs: dict[int, str] = {}             # nombre del archivo de cada canción
        self.stored: list[str] = []                 # los que se han añadido, en orden y con repeticiones
        self.deleted: list[int] = []
        self.rejected: set[str] = set()             # nombres de los que no se pueden leer
        self.sounds: dict[tuple[int, float], list[tuple[str, float, float]]] = {}
        self.error: Optional[Exception] = None
        self.searches = 0
        # Se detiene antes de añadir esta canción, o antes de buscar, hasta que se abra `gate`
        self.pause_at: Optional[str] = None
        self.paused = asyncio.Event()
        self.gate = asyncio.Event()

    @property
    def exists(self) -> bool:
        return bool(self.songs)

    async def store(self, files: Mapping[int, Path], on_stored: Callable[[int], None]) -> None:
        for file_id, path in files.items():
            await self._pause(path.name)
            if self.error:
                raise self.error
            if path.is_file() and path.name not in self.rejected:
                self.songs[file_id] = path.name
                self.stored.append(path.name)
                on_stored(file_id)

    async def delete(self, file_ids: Collection[int]) -> None:
        self.deleted += file_ids
        for file_id in file_ids:
            self.songs.pop(file_id, None)

    async def search(self, clips: Mapping[Path, float]) -> dict[Path, list[Hit]]:
        self.searches += 1
        await self._pause("search")
        if self.error:
            raise self.error
        numbers = {name: file_id for file_id, name in self.songs.items()}
        found = {}
        for clip, speed in clips.items():
            position = int(clip.read_text().split()[0])
            found[clip] = [Hit(numbers[name], score, second, rate=1) for name, score, second
                           in self.sounds.get((position, speed), ()) if name in numbers]
        return found

    async def _pause(self, moment: str) -> None:
        if moment == self.pause_at:
            self.paused.set()
            await self.gate.wait()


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
