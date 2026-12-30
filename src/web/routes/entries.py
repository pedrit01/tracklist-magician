"""
Correcciones del tracklist.
"""

import sqlite3

from fastapi import APIRouter

from src.web.errors import ApiError
from src.web.schemas import EntryOut, EntryPatch, NewEntry
from src.web.services import AppServices, Services
from src.web.store import StoredSet
from src.web.tracklist import EntryChanges

router = APIRouter(prefix="/api", tags=["tracklist"])


@router.post("/sets/{set_id}/entries", status_code=201)
async def add_entry(set_id: int, body: NewEntry, services: AppServices) -> EntryOut:
    stored = _editable_set(set_id, services)
    changes = EntryChanges(body.artist, body.title, body.version, body.position)
    return _entry_out(services.tracklists.add(set_id, changes), stored)


@router.patch("/entries/{entry_id}")
async def edit_entry(entry_id: int, body: EntryPatch, services: AppServices) -> EntryOut:
    """Edita una canción, identifica un tramo o confirma una dudosa."""
    stored = _set_of(entry_id, services)
    changes = EntryChanges(body.artist, body.title, body.version, body.position)
    if changes == EntryChanges():
        if not body.confirmed:
            raise ApiError(422, "nothing_to_change", "No has indicado ningún cambio")
        return _entry_out(services.tracklists.confirm(entry_id), stored)
    return _entry_out(services.tracklists.edit(entry_id, changes), stored)


@router.delete("/entries/{entry_id}", status_code=204)
async def remove_entry(entry_id: int, services: AppServices) -> None:
    _set_of(entry_id, services)
    services.tracklists.remove(entry_id)


@router.post("/entries/{entry_id}/restore")
async def restore_entry(entry_id: int, services: AppServices) -> EntryOut:
    """Deshace el borrado de una canción o recupera los datos del motor."""
    stored = _set_of(entry_id, services)
    return _entry_out(services.tracklists.restore(entry_id), stored)


def _set_of(entry_id: int, services: Services) -> StoredSet:
    return _editable_set(services.tracklists.get(entry_id)["set_id"], services)


def _editable_set(set_id: int, services: Services) -> StoredSet:
    stored = services.idle_set(set_id, "La sesión se está analizando. Espera a que termine o cancela el análisis")
    if stored.active_job_id is None:
        raise ApiError(409, "no_tracklist", "La sesión todavía no tiene tracklist")
    return stored


def _entry_out(row: sqlite3.Row, stored: StoredSet) -> EntryOut:
    return EntryOut.from_row(row, stored.info)
