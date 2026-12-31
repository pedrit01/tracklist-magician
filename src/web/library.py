"""
Biblioteca del usuario: crea el índice de su música y lo pone al día, en segundo plano.

Lo que hay que conservar está en la base de datos y en el índice; en memoria solo
queda el progreso. Se puede interrumpir en cualquier momento: la siguiente
actualización continúa con lo que faltaba.
"""

import asyncio
import logging
import shutil
import time
from dataclasses import dataclass, field
from itertools import batched
from pathlib import Path
from typing import Collection, Mapping, Optional

from src.library.files import convert, find_audio, read_details
from src.library.olaf import FingerprintIndex, IndexFailure
from src.process import in_parallel
from src.web.errors import ApiError
from src.web.library_files import FileStatus, LibraryFiles
from src.web.library_search import LibrarySearch
from src.web.settings import Settings

logger = logging.getLogger(__name__)

# Archivos de cada tanda. Olaf avisa de cada canción, así que solo cambia cada
# cuánto se comprueba que el disco sigue conectado
FILES_AT_ONCE = 200
# Los que hay que convertir ocupan hasta 20 MB cada uno hasta que se indexan
CONVERTED_AT_ONCE = 16
PROGRAMS_AT_ONCE = 6
# Sobra para una tanda. Con menos, Olaf podría dar por dañados archivos que están bien
MIN_FREE_BYTES = 500 * 1024 * 1024
# Antes de este tiempo la estimación de lo que falta no es de fiar
SECONDS_TO_ESTIMATE = 15


@dataclass(frozen=True)
class Problem:
    """Por qué se ha detenido una actualización. El mensaje es para el usuario."""

    code: str
    message: str


class UpdateStopped(Exception):
    def __init__(self, problem: Problem):
        super().__init__(problem.message)
        self.problem = problem


@dataclass
class UpdateProgress:
    """Lo que lleva hecho la actualización en marcha."""

    files_done: int = 0
    files_total: Optional[int] = None       # None mientras se recorre la carpeta
    started: float = field(default_factory=time.monotonic)

    @property
    def seconds_left(self) -> Optional[int]:
        elapsed = time.monotonic() - self.started
        if not self.files_done or elapsed < SECONDS_TO_ESTIMATE:
            return None
        return round(elapsed / self.files_done * (self.files_total - self.files_done))


@dataclass(frozen=True)
class LibraryStatus:
    folder: Optional[str]          # como la ve el usuario. None si no la ha configurado
    is_available: bool             # el disco está conectado
    songs: int
    pending: int
    skipped: int                   # muestras y mezclas
    unreadable: int
    updated_at: Optional[str]      # última actualización completa
    update: Optional[UpdateProgress]
    problem: Optional[Problem]     # de la última actualización, si se detuvo


class Library:
    def __init__(self, files: LibraryFiles, index: FingerprintIndex, settings: Settings):
        self._files = files
        self._index = index
        self._settings = settings
        self._folder = settings.mounted_music_dir
        self._task: Optional[asyncio.Task] = None
        self._progress: Optional[UpdateProgress] = None
        self._problem: Optional[Problem] = None

    # --- Arranque y parada ------------------------------------------------------------------

    def start(self) -> None:
        self._notice_lost_index()

    async def stop(self) -> None:
        if self._is_updating:
            self._task.cancel()
            await asyncio.wait({self._task})

    # --- Acciones del usuario ----------------------------------------------------------------

    async def status(self) -> LibraryStatus:
        # En otro hilo: un disco de red desconectado puede tardar mucho en responder
        is_available = self._folder is not None and await asyncio.to_thread(self._folder.is_dir)
        counts = self._files.counts()
        return LibraryStatus(
            folder=str(self._settings.music_dir) if self._folder else None, is_available=is_available,
            songs=counts[FileStatus.INDEXED], pending=counts[FileStatus.PENDING], skipped=counts[FileStatus.SKIPPED],
            unreadable=counts[FileStatus.UNREADABLE], updated_at=self._files.updated_at, update=self._progress,
            problem=self._problem)

    def unreadable_paths(self) -> list[str]:
        return self._files.unreadable_paths()

    def update(self) -> None:
        """Crea el índice, lo pone al día o continúa lo que quedó a medias."""
        if self._folder is None:
            raise ApiError(409, "library_not_configured", "Escribe la ruta de tu carpeta de música en TLM_MUSIC_DIR y "
                                                          "reinicia la aplicación")
        if self._is_updating:
            raise ApiError(409, "library_busy", "La biblioteca ya se está actualizando")
        self._problem = None
        self._progress = UpdateProgress()
        self._task = asyncio.create_task(self._update())

    async def cancel(self) -> None:
        if not self._is_updating:
            raise ApiError(409, "library_idle", "La biblioteca no se está actualizando")
        await self.stop()

    # --- Búsqueda --------------------------------------------------------------------------------

    def search_in(self, audio: Path) -> Optional[LibrarySearch]:
        """Para buscar las canciones de una sesión, o None si no hay dónde."""
        if self._folder is None or not self._files.counts()[FileStatus.INDEXED]:
            return None
        return LibrarySearch(self._files, self._index, audio)

    # --- Una actualización --------------------------------------------------------------------------

    @property
    def _is_updating(self) -> bool:
        return self._task is not None and not self._task.done()

    async def _update(self) -> None:
        try:
            await self._find_changes()
            await self._index_pending()
            self._files.save_update()
        except UpdateStopped as stop:
            self._problem = stop.problem
        except IndexFailure as failure:
            logger.error("El índice de la biblioteca ha fallado: %s", failure)
            self._problem = self._space_problem() or Problem(
                "index_failure", f"El índice no se puede leer o escribir. Si vuelve a pasar, borra la carpeta "
                                 f"{self._settings.library_dir.name} de los datos de la aplicación y actualiza otra vez "
                                 f"para volver a crearlo")
        except Exception:
            logger.exception("Fallo inesperado al actualizar la biblioteca")
            self._problem = Problem("internal_error", "Ha ocurrido un error inesperado")
        finally:
            self._progress = None

    def _notice_lost_index(self) -> None:
        if not self._index.exists:
            self._files.forget_index()

    async def _find_changes(self) -> None:
        self._notice_lost_index()
        try:
            found = await asyncio.to_thread(find_audio, self._folder, self._settings.music_exclude)
        except OSError as error:
            logger.warning("No se ha podido leer la carpeta de música: %s", error)
            found = []
        if not found:
            raise UpdateStopped(self._folder_problem())
        changes = self._files.compare(found)
        # En este orden, si se corta a mitad, la siguiente actualización lo termina
        await self._index.delete(changes.removed)
        self._files.apply(changes)

    async def _index_pending(self) -> None:
        self._progress = UpdateProgress(files_total=self._files.counts()[FileStatus.PENDING])
        rejected: dict[int, Path] = {}
        last = 0
        while files := self._files.pending(after=last, limit=FILES_AT_ONCE):
            rejected |= await self._add({file_id: self._folder / path for file_id, path in files.items()})
            await self._check_folder()
            last = max(files)
        for some in batched(rejected.items(), CONVERTED_AT_ONCE):
            await self._add_converted(dict(some))

    async def _add(self, songs: Mapping[int, Path]) -> dict[int, Path]:
        """Añade archivos al índice. Devuelve los que no se han podido leer."""
        if problem := self._space_problem():
            raise UpdateStopped(problem)
        details = dict(zip(songs, await in_parallel(read_details, songs.values(), PROGRAMS_AT_ONCE)))
        self._files.save_tags({file_id: item for file_id, item in details.items() if item.artist or item.title})
        rejected = dict(songs)

        def finish(file_ids: Collection[int], status: FileStatus) -> None:
            self._finish(file_ids, status)
            for file_id in file_ids:
                rejected.pop(file_id, None)

        finish([file_id for file_id, item in details.items() if item.duration is not None and not item.is_song],
               FileStatus.SKIPPED)
        await self._index.store({file_id: path for file_id, path in songs.items() if details[file_id].is_song},
                                lambda file_id: finish([file_id], FileStatus.INDEXED))
        return rejected

    async def _add_converted(self, files: Mapping[int, Path]) -> None:
        """Segundo intento con los que Olaf no ha podido leer. ffmpeg tolera más defectos."""
        folder = self._settings.temp_dir / "library"
        copies = {file_id: folder / f"{file_id}.wav" for file_id in files}
        folder.mkdir(parents=True, exist_ok=True)
        try:
            await in_parallel(lambda file_id: convert(files[file_id], copies[file_id]), files, PROGRAMS_AT_ONCE)
            rejected = await self._add(copies)
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        # Si el disco se ha desconectado, no es que los archivos estén dañados
        await self._check_folder()
        self._finish(rejected, FileStatus.UNREADABLE)

    def _finish(self, file_ids: Collection[int], status: FileStatus) -> None:
        self._files.set_status(file_ids, status)
        self._progress.files_done += len(file_ids)

    # --- Comprobaciones ---------------------------------------------------------------------------------

    async def _check_folder(self) -> None:
        if not await asyncio.to_thread(self._folder.is_dir):
            raise UpdateStopped(self._folder_problem())

    def _folder_problem(self) -> Problem:
        return Problem("folder_unavailable", f"No se encuentra música en {self._settings.music_dir}. Comprueba que el "
                                             f"disco está conectado y que la ruta es correcta")

    def _space_problem(self) -> Optional[Problem]:
        if shutil.disk_usage(self._settings.data_dir).free >= MIN_FREE_BYTES:
            return None
        return Problem("no_space", "No queda espacio en el disco para el índice. Libera unos 3 GB y continúa")
