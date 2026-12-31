"""
Preparar un análisis, seguirlo y cancelarlo.
"""

from typing import AsyncIterable

from fastapi import APIRouter, Depends
from fastapi.sse import EventSourceResponse

from src.core.sampling import INTERVAL_SECONDS, Precision
from src.sources.downloader import check_duration
from src.sources.links import resolve_link
from src.web.errors import ApiError
from src.web.schemas import EngineOut, EnginesOut, EstimateOut, JobOut, PrecisionOut, PreviewOut, PreviewRequest
from src.web.schemas import SetInfoOut
from src.web.services import AppServices

router = APIRouter(prefix="/api", tags=["análisis"])


@router.get("/engines")
async def list_engines(services: AppServices) -> EnginesOut:
    offers = services.engines.offers
    return EnginesOut(
        engines=[EngineOut.model_validate(offer) for offer in offers],
        precisions=[PrecisionOut(name=name, interval_seconds=INTERVAL_SECONDS[name]) for name in Precision],
        default_engine=offers[0].name, default_precision=Precision.NORMAL)


@router.post("/preview")
async def preview(body: PreviewRequest, services: AppServices) -> PreviewOut:
    """Datos de la sesión, sin guardarla ni descargar el audio."""
    info = await services.source.fetch_info(await resolve_link(body.url))
    check_duration(info, services.settings.max_duration_hours)
    existing = services.store.find_set(info.platform, info.external_id)
    return PreviewOut(**SetInfoOut.model_validate(info).model_dump(),
                      existing_set_id=existing.id if existing else None,
                      estimates=[EstimateOut.model_validate(item) for item in services.engines.estimates(info.duration)])


@router.post("/jobs/{job_id}/cancel")
async def cancel_job(job_id: int, services: AppServices) -> JobOut:
    await services.jobs.cancel(job_id)
    return JobOut.from_snapshot(services.jobs.snapshot(job_id))


async def _existing_job(job_id: int, services: AppServices) -> int:
    # Va aparte porque, una vez empezado el flujo, ya no se puede responder 404
    return services.jobs.snapshot(job_id).job.id


@router.get("/jobs/{job_id}/events", response_class=EventSourceResponse)
async def follow_job(services: AppServices, job_id: int = Depends(_existing_job)) -> AsyncIterable[JobOut]:
    """Estado actual y cada cambio posterior. Se cierra cuando el análisis termina."""
    try:
        async for snapshot in services.jobs.follow(job_id):
            yield JobOut.from_snapshot(snapshot)
    except ApiError:
        return   # el análisis se ha borrado mientras se seguía
