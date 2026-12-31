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

    # Carpeta con la música del usuario, tal como se ve en su equipo. Sin ella no hay biblioteca
    music_dir: Optional[Path] = None
    # Nombres de las subcarpetas que no se indexan, separados por comas
    music_exclude: Annotated[tuple[str, ...], NoDecode] = ()
    # Dónde están los discos del equipo dentro del contenedor
    host_root: Path = Path("/host")

    # Segundos entre peticiones a cada motor. Shazam admite 3 por minuto: con menos separación
    # no va más rápido y rechaza las demás (medido: design.md, apartado 5)
    shazam_min_interval: float = Field(default=20, ge=0)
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

    @property
    def library_dir(self) -> Path:
        """Índice de la música. Se puede volver a crear."""
        return self.data_dir / "library"

    @property
    def mounted_music_dir(self) -> Optional[Path]:
        """La carpeta de música, vista desde el contenedor."""
        return self.host_root / self.music_dir.relative_to("/") if self.music_dir else None

    @field_validator("allowed_hosts", "music_exclude", mode="before")
    @classmethod
    def _split_names(cls, value):
        return tuple(name.strip() for name in value.split(",") if name.strip()) if isinstance(value, str) else value

    @field_validator("allowed_hosts")
    @classmethod
    def _check_hosts(cls, hosts):
        if not hosts:
            raise ValueError("debe tener al menos un nombre")
        return tuple(host.lower() for host in hosts)

    @field_validator("music_dir")
    @classmethod
    def _check_music_dir(cls, folder):
        if folder and not folder.is_absolute():
            raise ValueError("debe ser la ruta completa de la carpeta, empezando por /")
        return folder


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
