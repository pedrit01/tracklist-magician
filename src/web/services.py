"""
Piezas que comparten las rutas. Se crean al arrancar la aplicación.
"""

from dataclasses import dataclass
from typing import Annotated, Protocol

from fastapi import Depends, Request

from src.sources.downloader import SetInfo
from src.sources.links import SetLink
from src.web.archive import Archive
from src.web.engine_catalog import EngineCatalog
from src.web.errors import ApiError
from src.web.jobs import AudioSource, JobManager
from src.web.settings import Settings
from src.web.store import Store, StoredSet
from src.web.tracklist import TracklistEditor


class SetSource(AudioSource, Protocol):
    async def fetch_info(self, link: SetLink) -> SetInfo: ...


@dataclass(frozen=True)
class Services:
    settings: Settings
    source: SetSource
    engines: EngineCatalog
    store: Store
    archive: Archive
    tracklists: TracklistEditor
    jobs: JobManager

    def existing_set(self, set_id: int) -> StoredSet:
        stored = self.store.get_set(set_id)
        if stored is None:
            raise ApiError(404, "not_found", "No existe esa sesión")
        return stored

    def idle_set(self, set_id: int, message: str) -> StoredSet:
        """Sesión que no se está analizando; si lo está, error 409 con ese mensaje."""
        stored = self.existing_set(set_id)
        job = self.store.latest_job(set_id)
        if job and not job.status.is_final:
            raise ApiError(409, "set_busy", message)
        return stored


async def _get_services(request: Request) -> Services:
    return request.app.state.services


AppServices = Annotated[Services, Depends(_get_services)]
