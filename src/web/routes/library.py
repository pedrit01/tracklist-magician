"""
Biblioteca del usuario: consultar, actualizar y cancelar.
"""

from fastapi import APIRouter

from src.web.schemas import LibraryOut
from src.web.services import AppServices, Services

router = APIRouter(prefix="/api/library", tags=["biblioteca"])


@router.get("")
async def get_library(services: AppServices) -> LibraryOut:
    return await _library_out(services)


@router.get("/unreadable")
async def list_unreadable(services: AppServices) -> list[str]:
    """Rutas de los archivos que no se han podido leer, desde la carpeta de música."""
    return services.library.unreadable_paths()


@router.post("/update", status_code=202)
async def update_library(services: AppServices) -> LibraryOut:
    """Indexa la música nueva o cambiada, y quita del índice la que ya no está."""
    services.library.update()
    return await _library_out(services)


@router.post("/cancel")
async def cancel_update(services: AppServices) -> LibraryOut:
    """Detiene la actualización. Lo indexado se conserva."""
    await services.library.cancel()
    return await _library_out(services)


async def _library_out(services: Services) -> LibraryOut:
    return LibraryOut.model_validate(await services.library.status())
