"""
Motivos por los que una sesión no se puede consultar o descargar.
"""


class SourceError(Exception):
    """Error previsto. `code` lo identifica y el mensaje es para el usuario."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message
