"""
Creación de la aplicación web.
"""

from contextlib import asynccontextmanager
from typing import AsyncIterator, Mapping, Optional

from fastapi import FastAPI

from src import __version__
from src.engines.pacing import PacedEngine
from src.engines.shazam import ShazamEngine
from src.library.olaf import FingerprintIndex
from src.sources.downloader import Downloader
from src.web.archive import Archive
from src.web.database import Database
from src.web.engine_catalog import EngineCatalog
from src.web.errors import add_error_handlers
from src.web.jobs import AudioSource, JobManager, Recognizer
from src.web.library import Library
from src.web.library_files import LibraryFiles
from src.web.routes import analysis, entries, export, library, sets, system
from src.web.security import LocalOnlyMiddleware
from src.web.services import Services
from src.web.settings import Settings
from src.web.spa import mount_spa
from src.web.store import Store
from src.web.tracklist import TracklistEditor


def create_app(settings: Settings, source: Optional[AudioSource] = None,
               engines: Optional[Mapping[str, Recognizer]] = None, index: Optional[FingerprintIndex] = None) -> FastAPI:
    """Crea la aplicación. Los tests pasan una descarga, unos motores y un índice simulados."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        own_engines = _create_engines(settings) if engines is None else {}
        running_engines = own_engines if engines is None else engines
        set_source = source or Downloader(settings.temp_dir)
        database = Database(settings.database_path)
        store = Store(database)
        music = Library(LibraryFiles(database), index or FingerprintIndex(settings.library_dir), settings)
        jobs = JobManager(store, set_source, running_engines, music, settings.temp_dir)
        app.state.services = Services(
            settings=settings, source=set_source, engines=EngineCatalog(settings, running_engines), store=store,
            archive=Archive(database), tracklists=TracklistEditor(database), jobs=jobs, library=music)
        music.start()
        jobs.start()
        try:
            yield
        finally:
            await jobs.stop()
            await music.stop()
            for engine in own_engines.values():
                await engine.close()
            database.close()

    app = FastAPI(title="Tracklist Magician", version=__version__, lifespan=lifespan)
    add_error_handlers(app)
    app.add_middleware(LocalOnlyMiddleware, allowed_hosts=settings.allowed_hosts)
    for module in (system, analysis, sets, entries, export, library):
        app.include_router(module.router)
    if settings.static_dir:
        mount_spa(app, settings.static_dir)   # la última: responde a cualquier ruta
    return app


def _create_engines(settings: Settings) -> dict[str, PacedEngine]:
    return {ShazamEngine.name: PacedEngine(ShazamEngine(), settings.shazam_min_interval)}
