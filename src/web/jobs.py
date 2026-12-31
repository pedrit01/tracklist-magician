"""
Análisis en segundo plano: cola, proceso completo, cancelación y progreso.

Los análisis van de uno en uno. Lo que hay que conservar está en la base de
datos; en memoria solo queda el progreso del que está en marcha.
"""

import asyncio
import logging
import shutil
from dataclasses import dataclass, replace
from pathlib import Path
from typing import AsyncIterator, Callable, Collection, Iterable, Mapping, Optional, Protocol

from src.core.combining import combine
from src.core.merging import build_entries, is_same_song, separate_unanalyzed
from src.core.models import Clip, Match, TracklistEntry
from src.core.published import read_published
from src.core.sampling import INTERVAL_SECONDS, ORIGINAL_SPEED, Precision, first_pass, second_pass, speeds_from
from src.core.titles import is_dj_set
from src.engines.base import EngineAuthError, EngineRateLimited, EngineUnavailable
from src.engines.pacing import WaitListener
from src.sources.audio import check_complete, extract_clip, has_sound, read_duration
from src.sources.downloader import SetInfo
from src.sources.errors import SourceError
from src.sources.links import SetLink
from src.web.errors import ApiError
from src.web.library import Library
from src.web.library_search import LibrarySearch
from src.web.store import JobStatus, Store, StoredJob

logger = logging.getLogger(__name__)

# Parte de los fragmentos que puede acabar en error sin invalidar el análisis
MAX_FAILED_FRACTION = 0.1
# Si el motor no responde a ninguno de los primeros, está caído: no se prueba con el resto
FAILURES_WITHOUT_ANSWER = 3


class AudioSource(Protocol):
    async def fetch_info(self, link: SetLink) -> SetInfo: ...

    async def download(self, info: SetInfo, folder: Path, on_progress: Callable[[float], None]) -> Path: ...


class Recognizer(Protocol):
    is_paid: bool

    async def recognize(self, clip: Path, on_wait: Optional[WaitListener] = None) -> Optional[Match]: ...


class AnalysisError(Exception):
    """El análisis no puede continuar. El mensaje es para el usuario."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class _Tally:
    """Lo ocurrido con el motor en este intento, sumando las dos pasadas."""

    answered: int = 0          # fragmentos
    failed: int = 0
    requests: int = 0
    # Por la que empieza cada fragmento: un DJ suele acelerar igual los temas seguidos
    speed: float = ORIGINAL_SPEED
    last_match: Optional[Match] = None

    def recognized(self, match: Match, speed: float) -> None:
        # Un acierto suelto no basta para cambiar de velocidad: ralentizar también da
        # canciones equivocadas, y empezar por una velocidad que no toca, más aún
        if self.last_match and is_same_song(match, self.last_match):
            self.speed = speed
        self.last_match = match

    @property
    def requests_per_clip(self) -> float:
        # Los que están en silencio no gastan ninguna
        return max(1, self.requests / (self.answered + self.failed))

    def is_hopeless(self, total: int) -> bool:
        never_answered = self.answered == 0 and self.failed >= FAILURES_WITHOUT_ANSWER
        return never_answered or self.failed > total * MAX_FAILED_FRACTION


@dataclass(frozen=True)
class LiveProgress:
    """Lo que no se guarda en la base de datos."""

    download_percent: int = 0
    library_percent: Optional[int] = None    # solo mientras se busca en la biblioteca
    tracks_found: int = 0
    waiting: bool = False      # el motor ha pedido ir más despacio
    requests_per_clip: float = 1


@dataclass(frozen=True)
class JobSnapshot:
    job: StoredJob
    queue_position: Optional[int]
    live: LiveProgress


class JobManager:
    def __init__(self, store: Store, source: AudioSource, engines: Mapping[str, Recognizer], library: Library,
                 temp_dir: Path):
        self._store = store
        self._source = source
        self._engines = engines
        self._library = library
        self._temp_dir = temp_dir
        self._worker: Optional[asyncio.Task] = None
        self._current: Optional[asyncio.Task] = None
        self._current_job_id: Optional[int] = None
        self._live = LiveProgress()
        self._work_available = asyncio.Event()
        self._changed = asyncio.Event()

    # --- Arranque y parada --------------------------------------------------------------

    def start(self) -> None:
        """Recupera lo que quedó de la ejecución anterior y empieza con la cola."""
        shutil.rmtree(self._temp_dir, ignore_errors=True)
        self._temp_dir.mkdir(parents=True, exist_ok=True)
        self._store.fail_interrupted_jobs()
        self._worker = asyncio.create_task(self._work())

    async def stop(self) -> None:
        """Para el análisis en curso, que al volver a arrancar quedará como interrumpido."""
        if self._worker:
            self._worker.cancel()
            await asyncio.wait({self._worker})

    # --- Acciones del usuario ---------------------------------------------------------------

    def enqueue(self, set_id: int, engine: str, precision: Precision, discard_edits: bool = False) -> StoredJob:
        """Analiza una sesión, por primera vez o de nuevo."""
        self._check_can_start(set_id, discard_edits)
        return self._queued(self._store.add_job(set_id, engine, precision))

    def retry(self, job_id: int, discard_edits: bool = False) -> StoredJob:
        """Continúa un análisis fallido o cancelado donde se quedó."""
        job = self._get(job_id)
        self._check_can_start(job.set_id, discard_edits)
        if job.status is JobStatus.COMPLETED:
            raise ApiError(409, "job_completed", "Este análisis ya terminó bien")
        return self._queued(self._store.requeue_job(job_id))

    async def cancel(self, job_id: int) -> StoredJob:
        if self._get(job_id).status.is_final:
            raise ApiError(409, "job_finished", "El análisis ya ha terminado")
        if job_id == self._current_job_id and self._current:
            task = self._current
            task.cancel()
            await asyncio.wait({task})
        # Si acabó justo antes de cancelarlo, se queda como estaba
        self._store.stop_job(job_id, JobStatus.CANCELLED)
        self._publish()
        return self._get(job_id)

    # --- Progreso -----------------------------------------------------------------------------

    def snapshot(self, job_id: int) -> JobSnapshot:
        live = self._live if job_id == self._current_job_id else LiveProgress()
        return JobSnapshot(self._get(job_id), self._store.queue_position(job_id), live)

    async def follow(self, job_id: int) -> AsyncIterator[JobSnapshot]:
        """Estado actual y cada cambio posterior, hasta que termina.

        Quien lee despacio se salta los estados intermedios, no se los acumula.
        """
        previous = None
        while True:
            changed = self._changed
            current = self.snapshot(job_id)
            if current != previous:
                yield current
                previous = current
            if current.job.status.is_final:
                return
            await changed.wait()

    def _publish(self) -> None:
        changed, self._changed = self._changed, asyncio.Event()
        changed.set()

    def _update_live(self, **changes) -> None:
        updated = replace(self._live, **changes)
        if updated != self._live:
            self._live = updated
            self._publish()

    # --- Cola -----------------------------------------------------------------------------------

    async def _work(self) -> None:
        while True:
            self._work_available.clear()
            job = self._store.next_queued_job()
            if job is None:
                await self._work_available.wait()
                continue
            self._live = LiveProgress()
            self._current_job_id = job.id
            self._current = asyncio.create_task(self._run(job))
            try:
                await asyncio.wait({self._current})
                if self._current.cancelled():
                    self._store.stop_job(job.id, JobStatus.CANCELLED)
            finally:
                # Solo sigue en marcha si se está cerrando la aplicación
                if not self._current.done():
                    self._current.cancel()
                    await asyncio.wait({self._current})
                self._current = self._current_job_id = None
            self._publish()

    async def _run(self, job: StoredJob) -> None:
        folder = self._temp_dir / str(job.id)
        try:
            try:
                entries = await self._analyze(job, folder)
            finally:
                shutil.rmtree(folder, ignore_errors=True)
            self._store.complete_job(job.id, entries)
        except (SourceError, AnalysisError) as error:
            self._store.stop_job(job.id, JobStatus.FAILED, error.code, error.message)
        except Exception:
            logger.exception("Fallo inesperado en el análisis %s", job.id)
            self._store.stop_job(job.id, JobStatus.FAILED, "internal_error", "Ha ocurrido un error inesperado")

    # --- Un análisis ------------------------------------------------------------------------------

    async def _analyze(self, job: StoredJob, folder: Path) -> list[TracklistEntry]:
        info = self._store.get_set(job.set_id).info
        self._store.start_download(job.id)
        self._publish()
        info = replace(info, description=await self._description(job.set_id, info))
        audio = await self._source.download(
            info, folder, lambda fraction: self._update_live(download_percent=int(fraction * 100)))
        real_duration = await read_duration(audio)
        check_complete(real_duration, info.duration)

        self._store.start_recognition(job.id)
        self._publish()
        # Entre descargas la duración real puede variar un poco; la anunciada, no.
        # Usar la menor mantiene las mismas posiciones al reintentar.
        duration = min(real_duration, info.duration)
        first = first_pass(duration, job.precision)
        library, tally = self._library.search_in(audio), _Tally()
        await self._search_library(job, library, first)
        await self._recognize(job, info, audio, first, len(first), tally, try_speeds=True)

        answered = self._store.answered_clips(job.id)
        entries = build_entries([answered[position] for position in first if position in answered], info.duration)
        second = second_pass(first, entries)
        await self._search_library(job, library, second)
        await self._recognize(job, info, audio, second, len(first) + len(second), tally, try_speeds=False)
        return _tracklist(self._store.answered_clips(job.id), info, job.precision)

    async def _description(self, set_id: int, info: SetInfo) -> str:
        """Descripción de la sesión. Las que se guardaron sin ella se consultan ahora."""
        if info.description is not None:
            return info.description
        try:
            fetched = await self._source.fetch_info(SetLink(info.platform, info.url))
        except SourceError:
            return ""       # solo es una ayuda: el análisis puede seguir sin ella
        self._store.save_description(set_id, fetched.description or "")
        return fetched.description or ""

    async def _search_library(self, job: StoredJob, library: Optional[LibrarySearch],
                              positions: Collection[int]) -> None:
        """Guarda los fragmentos que reconoce la biblioteca: por ellos no se pregunta al motor."""
        if library is None or not positions:
            return
        self._update_live(library_percent=0)
        try:
            matches = await library.find(
                positions, lambda fraction: self._update_live(library_percent=int(fraction * 100)))
        except Exception:
            # El motor puede reconocerlos todos: el análisis sigue sin ella
            logger.exception("Ha fallado la búsqueda en la biblioteca del análisis %s", job.id)
            matches = {}
        for position, match in matches.items():
            self._store.save_clip(job.id, Clip(position, match))
        self._update_live(library_percent=None)

    async def _recognize(self, job: StoredJob, info: SetInfo, audio: Path, positions: Iterable[int],
                         total: int, tally: _Tally, try_speeds: bool) -> None:
        """Pregunta al motor por los fragmentos que aún no tienen respuesta."""
        engine = self._engines[job.engine]
        # Cada velocidad es otra petición, y en un motor de pago otro cobro
        try_speeds = try_speeds and not engine.is_paid
        clips = self._store.answered_clips(job.id)
        self._store.set_clips_total(job.id, total)
        self._show_found(job, info, clips)
        for position in positions:
            if position in clips:
                continue
            speeds = speeds_from(tally.speed) if try_speeds else (tally.speed,)
            try:
                match = await self._ask(engine, audio, position, speeds, tally)
            except EngineAuthError as error:
                raise AnalysisError("engine_auth", str(error)) from None
            except EngineRateLimited:
                raise AnalysisError("engine_limited", "El motor está limitando las peticiones. Reinténtalo más "
                                                      "tarde: se conserva lo ya reconocido") from None
            except EngineUnavailable as error:
                tally.failed += 1
                self._store.save_failed_clip(job.id, position)
                if tally.is_hopeless(total):
                    raise AnalysisError("engine_unavailable", f"{error}. Reinténtalo más tarde: se conserva lo ya "
                                                              f"reconocido") from None
            else:
                tally.answered += 1
                clips[position] = Clip(position, match)
                self._store.save_clip(job.id, clips[position])
            self._live = replace(self._live, requests_per_clip=tally.requests_per_clip)
            self._show_found(job, info, clips)

    async def _ask(self, engine: Recognizer, audio: Path, position: int, speeds: Iterable[float],
                   tally: _Tally) -> Optional[Match]:
        """Pregunta por un fragmento a cada velocidad, hasta que una da una canción."""
        path = audio.with_name("clip.wav")
        for speed in speeds:
            await extract_clip(audio, position, path, speed)
            if not has_sound(path):
                return None
            tally.requests += 1
            match = await engine.recognize(path, lambda seconds: self._update_live(waiting=True))
            if match and not is_dj_set(match.artist, match.title):
                tally.recognized(match, speed)
                return match
        return None

    def _show_found(self, job: StoredJob, info: SetInfo, clips: Mapping[int, Clip]) -> None:
        """Pone al día el tracklist de la sesión, que ya se queda así si el análisis se para."""
        entries = _tracklist(clips, info, job.precision)
        if clips:
            self._store.save_progress(job.id, entries)
        # Las propuestas del autor no son canciones encontradas
        tracks = sum(entry.detections > 0 for entry in entries)
        self._live = replace(self._live, tracks_found=tracks, waiting=False)
        self._publish()

    # --- Comprobaciones -------------------------------------------------------------------------------

    def _get(self, job_id: int) -> StoredJob:
        job = self._store.get_job(job_id)
        if job is None:
            raise ApiError(404, "not_found", "No existe ese análisis")
        return job

    def _check_can_start(self, set_id: int, discard_edits: bool) -> None:
        latest = self._store.latest_job(set_id)
        if latest and not latest.status.is_final:
            raise ApiError(409, "set_busy", "La sesión ya tiene un análisis en cola o en curso")
        if self._store.has_edits(set_id) and not discard_edits:
            raise ApiError(409, "edits_would_be_lost", "Has corregido este tracklist y las correcciones se perderán")

    def _queued(self, job: StoredJob) -> StoredJob:
        self._work_available.set()
        self._publish()
        return job


def _tracklist(clips: Mapping[int, Clip], info: SetInfo, precision: Precision) -> list[TracklistEntry]:
    """Canciones y tramos de la sesión, con los fragmentos respondidos hasta ahora."""
    entries = build_entries(clips.values(), info.duration)
    entries = separate_unanalyzed(entries, clips.keys(), INTERVAL_SECONDS[precision])
    return combine(entries, read_published(info.description or "", info.duration), info.duration)
