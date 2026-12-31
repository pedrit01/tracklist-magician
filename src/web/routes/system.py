"""
Estado del servicio.
"""

from importlib.metadata import version

from fastapi import APIRouter
from pydantic import BaseModel

from src import __version__

router = APIRouter(prefix="/api", tags=["sistema"])


class Health(BaseModel):
    status: str
    version: str
    # Versión de yt-dlp: si es antigua, las descargas pueden dejar de funcionar
    downloader_version: str


@router.get("/health")
def health() -> Health:
    return Health(status="ok", version=__version__, downloader_version=version("yt-dlp"))
