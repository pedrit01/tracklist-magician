"""
Arranque del servicio: python -m src.web
"""

import sys

import uvicorn

from src.web.app import create_app
from src.web.settings import SettingsError, load_settings


def main() -> None:
    try:
        settings = load_settings()
    except SettingsError as error:
        sys.exit(str(error))
    # Un solo proceso: el estado de los análisis en curso vive en memoria.
    # Dentro del contenedor escucha en todas las interfaces; quien limita el
    # acceso al propio equipo es el puerto publicado en 127.0.0.1.
    uvicorn.run(create_app(settings), host="0.0.0.0", port=settings.port)


if __name__ == "__main__":
    main()
