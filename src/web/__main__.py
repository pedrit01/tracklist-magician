"""
Arranque del servicio: python -m src.web
"""

import sys

import uvicorn

from src.web.app import create_app
from src.web.settings import SettingsError, check_data_dir, load_settings


def main() -> None:
    try:
        settings = load_settings()
        check_data_dir(settings.data_dir)
    except SettingsError as error:
        sys.exit(str(error))
    # Un solo proceso: el estado de los análisis en curso vive en memoria.
    # Dentro del contenedor escucha en todas las interfaces; quien limita el
    # acceso al propio equipo es el puerto publicado en 127.0.0.1.
    # Las páginas que siguen un análisis mantienen su conexión abierta: sin un
    # límite, el servicio las esperaría y no llegaría a cerrarse.
    uvicorn.run(create_app(settings), host="0.0.0.0", port=settings.port, timeout_graceful_shutdown=2)


if __name__ == "__main__":
    main()
