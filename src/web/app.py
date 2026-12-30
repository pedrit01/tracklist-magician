"""
Creación de la aplicación web.
"""

from fastapi import FastAPI

from src import __version__
from src.web.errors import add_error_handlers
from src.web.routes import system
from src.web.settings import Settings


def create_app(settings: Settings) -> FastAPI:
    app = FastAPI(title="Tracklist Magician", version=__version__)
    app.state.settings = settings
    add_error_handlers(app)
    app.include_router(system.router)
    return app
