"""
Sesiones guardadas: crear, consultar, buscar, volver a analizar y borrar.
"""

from typing import Annotated

from fastapi import APIRouter, Query, Response

from src.core.models import EntryKind
from src.core.published import count_songs, read_published
from src.sources.downloader import check_duration
from src.sources.links import Platform, resolve_link
from src.web.archive import ArchiveQuery, SortField, SortOrder, identified_percent
from src.web.schemas import (AnalysisOut, ArchivePageOut, EntryOut, JobOut, NewJob, NewSet, SetInfoOut, SetOut)
from src.web.services import AppServices, Services
from src.web.store import JobStatus, StoredSet

router = APIRouter(prefix="/api/sets", tags=["sesiones"])


@router.post("", status_code=202, responses={200: {"description": "La sesión ya existía", "model": SetOut}})
async def create_set(body: NewSet, response: Response, services: AppServices) -> SetOut:
    """Guarda la sesión y pone en cola su análisis. Si ya estaba, la devuelve sin analizarla."""
    info = await services.source.fetch_info(await resolve_link(body.url))
    # Desde aquí no hay esperas: dos peticiones a la vez no pueden crear la misma sesión
    existing = services.store.find_set(info.platform, info.external_id)
    if existing:
        response.status_code = 200
        return _set_out(existing, services)
    check_duration(info, services.settings.max_duration_hours)
    services.engines.check(body.engine, body.precision, info.duration)
    created = services.store.add_set(info)
    services.jobs.enqueue(created.id, body.engine, body.precision)
    return _set_out(created, services)


@router.get("")
async def list_sets(
    services: AppServices,
    q: Annotated[str, Query(max_length=200)] = "",
    platform: Platform | None = None,
    status: JobStatus | None = None,
    sort: SortField = SortField.DATE,
    order: SortOrder = SortOrder.DESC,
    page: Annotated[int, Query(ge=1, le=10**6)] = 1,
) -> ArchivePageOut:
    return ArchivePageOut.from_page(services.archive.search(ArchiveQuery(q, platform, status, sort, order, page)))


@router.get("/{set_id}")
async def get_set(set_id: int, services: AppServices) -> SetOut:
    return _set_out(services.existing_set(set_id), services)


@router.delete("/{set_id}", status_code=204)
async def delete_set(set_id: int, services: AppServices) -> None:
    services.idle_set(set_id, "La sesión se está analizando. Cancela el análisis antes de borrarla")
    services.archive.delete(set_id)


@router.post("/{set_id}/jobs", status_code=202)
async def analyze_again(set_id: int, body: NewJob, services: AppServices) -> JobOut:
    """Continúa el último análisis si se quedó a medias, o empieza otro."""
    stored = services.existing_set(set_id)
    latest = services.store.latest_job(set_id)
    engine, precision = body.engine or latest.engine, body.precision or latest.precision
    services.engines.check(engine, precision, stored.info.duration)
    unfinished = latest.status in (JobStatus.FAILED, JobStatus.CANCELLED)
    if unfinished and (engine, precision) == (latest.engine, latest.precision):
        job = services.jobs.retry(latest.id, body.discard_edits)
    else:
        job = services.jobs.enqueue(set_id, engine, precision, body.discard_edits)
    return JobOut.from_snapshot(services.jobs.snapshot(job.id))


def _set_out(stored: StoredSet, services: Services) -> SetOut:
    store, info = services.store, stored.info
    latest = store.latest_job(stored.id)
    analysis = store.get_job(stored.active_job_id) if stored.active_job_id else None
    entries = store.list_entries(stored.id)
    unidentified = sum(row["end_position"] - row["position"] for row in entries
                       if row["kind"] == EntryKind.UNIDENTIFIED)
    return SetOut(
        **SetInfoOut.model_validate(info).model_dump(),
        id=stored.id, created_at=stored.created_at,
        job=JobOut.from_snapshot(services.jobs.snapshot(latest.id)) if latest else None,
        analysis=AnalysisOut.model_validate(analysis) if analysis else None,
        has_edits=store.has_edits(stored.id),
        track_count=sum(row["kind"] == EntryKind.TRACK for row in entries),
        identified_percent=identified_percent(info.duration, unidentified) if analysis else None,
        published_count=count_songs(read_published(info.description or "", info.duration)),
        entries=[EntryOut.from_row(row, info) for row in entries])
