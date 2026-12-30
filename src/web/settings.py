"""
Configuración del servicio, leída de variables de entorno TLM_*.
"""

import tempfile
from pathlib import Path
from typing import Annotated, Optional

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

ENV_PREFIX = "TLM_"


class SettingsError(ValueError):
    """Configuración no válida. El mensaje nombra cada variable con problemas."""


class Settings(BaseSettings):
    """Cada campo se cambia con TLM_<NOMBRE>, p. ej. TLM_PORT=9000."""

    # docker compose pasa como texto vacío las variables sin definir
    model_config = SettingsConfigDict(env_prefix=ENV_PREFIX, env_ignore_empty=True)

    data_dir: Path = Path("/data")
    # Interfaz compilada. Sin ella solo se sirve la API
    static_dir: Optional[Path] = None
    port: int = Field(default=8001, ge=1, le=65535)
    # Nombres con los que se puede abrir la aplicación, separados por comas
    allowed_hosts: Annotated[tuple[str, ...], NoDecode] = ("localhost", "127.0.0.1")
    max_duration_hours: float = Field(default=6, gt=0)

    # Segundos entre peticiones a cada motor. Con 13, Shazam aún rechaza algunas, pero
    # separarlas más hace el análisis más lento (medido: design.md, apartado 5)
    shazam_min_interval: float = Field(default=13, ge=0)
    audd_min_interval: float = Field(default=0.2, ge=0)

    # Sin clave, AudD no está disponible
    audd_api_token: Optional[SecretStr] = None
    audd_price_per_1000: float = Field(default=5, ge=0)   # dólares
    audd_max_requests: int = Field(default=1000, ge=1)    # por análisis

    @property
    def database_path(self) -> Path:
        return self.data_dir / "tracklist-magician.sqlite3"

    @property
    def temp_dir(self) -> Path:
        """Audio descargado. Se vacía en cada arranque."""
        return self.data_dir / "tmp"

    @field_validator("allowed_hosts", mode="before")
    @classmethod
    def _split_hosts(cls, value):
        if not isinstance(value, str):
            return value
        hosts = tuple(host.strip().lower() for host in value.split(",") if host.strip())
        if not hosts:
            raise ValueError("debe tener al menos un nombre")
        return hosts


def load_settings() -> Settings:
    """Lee la configuración del entorno.

    Raises:
        SettingsError: alguna variable no es válida. El mensaje no incluye los
            valores, para no escribir la clave de AudD en los registros.
    """
    try:
        return Settings()
    except ValidationError as error:
        problems = [f"{ENV_PREFIX}{str(item['loc'][0]).upper()}: {item['msg']}" for item in error.errors()]
        raise SettingsError("Configuración no válida. " + "; ".join(problems)) from None


def check_data_dir(folder: Path) -> None:
    """Comprueba que se puede escribir en la carpeta de datos.

    Raises:
        SettingsError: no se puede. El mensaje indica la carpeta y la causa.
    """
    try:
        folder.mkdir(parents=True, exist_ok=True)
        tempfile.TemporaryFile(dir=folder).close()
    except OSError as error:
        raise SettingsError(f"No se puede escribir en la carpeta de datos {folder} ({error.strerror}). "
                            "Revisa los permisos de la carpeta montada en ella") from None
