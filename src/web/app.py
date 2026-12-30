"""
Creación de la aplicación web.
"""

from contextlib import asynccontextmanager
from typing import AsyncIterator, Mapping, Optional

from fastapi import FastAPI

from src import __version__
from src.engines.pacing import PacedEngine
from src.engines.shazam import ShazamEngine
from src.sources.downloader import Downloader
from src.web.database import Database
from src.web.errors import add_error_handlers
from src.web.jobs import AudioSource, JobManager, Recognizer
from src.web.routes import system
from src.web.settings import Settings
from src.web.store import Store


def create_app(settings: Settings, source: Optional[AudioSource] = None,
               engines: Optional[Mapping[str, Recognizer]] = None) -> FastAPI:
    """Crea la aplicación. Los tests pasan una descarga y unos motores simulados."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        own_engines = _create_engines(settings) if engines is None else {}
        database = Database(settings.database_path)
        app.state.store = Store(database)
        app.state.jobs = JobManager(app.state.store, source or Downloader(settings.temp_dir),
                                    engines if engines is not None else own_engines, settings.temp_dir)
        app.state.jobs.start()
        try:
            yield
        finally:
            await app.state.jobs.stop()
            for engine in own_engines.values():
                await engine.close()
            database.close()

    app = FastAPI(title="Tracklist Magician", version=__version__, lifespan=lifespan)
    app.state.settings = settings
    add_error_handlers(app)
    app.include_router(system.router)
    return app


def _create_engines(settings: Settings) -> dict[str, PacedEngine]:
    return {ShazamEngine.name: PacedEngine(ShazamEngine(), settings.shazam_min_interval)}
