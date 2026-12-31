"""
Sirve la interfaz compilada desde la propia API.

La interfaz gestiona sus direcciones en el navegador (/sesiones/12), así que lo
que no es de la API ni un archivo devuelve index.html.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from src.web.errors import ApiError

_HEADERS = {
    # Las carátulas y miniaturas vienen de los servidores de cada plataforma
    "Content-Security-Policy": "default-src 'self'; img-src 'self' https: data:; font-src 'self' data:; "
                               "object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


def mount_spa(app: FastAPI, static_dir: Path) -> None:
    root = static_dir.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    async def serve_interface(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise ApiError(404, "not_found", "No existe lo que buscas")
        file = (root / path).resolve()
        if path and file.is_relative_to(root) and file.is_file():
            # Los nombres de assets/ cambian con su contenido: se pueden guardar para siempre
            cache = "public, max-age=31536000, immutable" if path.startswith("assets/") else "no-cache"
            return FileResponse(file, headers={**_HEADERS, "Cache-Control": cache})
        return FileResponse(root / "index.html", headers={**_HEADERS, "Cache-Control": "no-cache"})
