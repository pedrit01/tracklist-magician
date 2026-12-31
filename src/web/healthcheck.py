"""
Comprobación de estado para Docker: python -m src.web.healthcheck

Termina con error si el servicio no responde.
"""

import sys
from urllib.request import Request, urlopen

from src.web.settings import Settings, load_settings

TIMEOUT_SECONDS = 5


def health_request(settings: Settings) -> Request:
    # El servicio rechaza los nombres que no están permitidos, también desde aquí
    return Request(f"http://127.0.0.1:{settings.port}/api/health", headers={"Host": settings.allowed_hosts[0]})


def main() -> None:
    try:
        urlopen(health_request(load_settings()), timeout=TIMEOUT_SECONDS).close()
    except OSError as error:
        sys.exit(f"El servicio no responde: {error}")


if __name__ == "__main__":
    main()
