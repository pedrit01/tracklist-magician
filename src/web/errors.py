"""
Errores de la API, siempre con la forma {"code": ..., "message": ...}.
"""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

# Mensajes para los errores que genera el propio framework
_HTTP_ERRORS = {
    404: ("not_found", "No existe lo que buscas"),
    405: ("method_not_allowed", "Esta operación no está permitida aquí"),
}


class ApiError(Exception):
    """Error previsto. El mensaje es para el usuario."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def add_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, error: ApiError) -> JSONResponse:
        return _response(error.status, error.code, error.message)

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, error: HTTPException) -> JSONResponse:
        code, message = _HTTP_ERRORS.get(error.status_code, ("http_error", "No se ha podido completar la petición"))
        return _response(error.status_code, code, message, error.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
        # El primer elemento de "loc" es dónde estaba el dato (body, query…)
        fields = {".".join(str(part) for part in item["loc"][1:]) for item in error.errors()}
        names = ", ".join(sorted(field for field in fields if field))
        message = f"Datos no válidos: {names}" if names else "Datos no válidos"
        return _response(422, "invalid_request", message)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, error: Exception) -> JSONResponse:
        # Starlette registra la excepción completa; al usuario no se le muestran detalles
        return _response(500, "internal_error", "Ha ocurrido un error inesperado")


def _response(status: int, code: str, message: str, headers=None) -> JSONResponse:
    return JSONResponse({"code": code, "message": message}, status_code=status, headers=headers)
