"""
Metadatos y audio de una sesión, con yt-dlp.

yt-dlp se ejecuta como un programa aparte: así se puede parar al cancelar y un
fallo suyo no afecta al servicio.
"""

import asyncio
import json
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, Sequence

from src.core.sampling import CLIP_SECONDS
from src.sources.errors import SourceError
from src.sources.links import Platform, SetLink
from src.sources.process import running

INFO_TIMEOUT_SECONDS = 30
MAX_AUDIO_KBPS = 192
# Ninguna plataforma admite descripciones más largas
MAX_DESCRIPTION_LENGTH = 20_000
# Espacio libre que se deja además del audio
FREE_SPACE_MARGIN_BYTES = 200 * 1024 * 1024

_OPTIONS = (
    "--ignore-config", "--no-playlist", "--no-cache-dir",
    # Solo páginas de una sesión en las tres plataformas, aunque el enlace fuese otro
    "--use-extractors", ",".join(Platform),
    "--socket-timeout", "15", "--retries", "3",
    "--format", f"bestaudio[abr<={MAX_AUDIO_KBPS}]/bestaudio/best",
)
_PROGRESS_TEMPLATE = ("download:%(progress.{downloaded_bytes,total_bytes,total_bytes_estimate,"
                      "fragment_index,fragment_count})j")

_LIVE = ("live", "Es una emisión en directo. Podrás analizarla cuando termine")
_OUTDATED = ("downloader_outdated",
             "La plataforma ha cambiado y esta versión no puede descargar la sesión. Actualiza la aplicación")

# Texto en el error de yt-dlp → código y mensaje. Gana el primero que aparece.
_ERRORS: tuple[tuple[tuple[str, ...], tuple[str, str]], ...] = (
    (("not a bot", "http error 429"),
     ("platform_blocked", "La plataforma está limitando las descargas desde tu conexión. Inténtalo más tarde")),
    (("confirm your age", "age-restricted", "inappropriate for some users"),
     ("age_restricted", "La sesión tiene restricción de edad y no se puede analizar")),
    (("geo restriction", "in your country", "from your location"),
     ("geo_restricted", "La sesión no está disponible en tu país")),
    (("private video", "video is private"), ("private", "La sesión es privada")),
    (("live event will begin", "premieres in", "live stream recording is not available"), _LIVE),
    (("drm protected", "requires payment", "premium", "track is restricted", "play limit"),
     ("paid", "La sesión es de pago o está protegida")),
    (("registered users", "join this channel", "members-only", "login required", "sign in"),
     ("login_required", "La plataforma pide iniciar sesión para reproducir esta sesión")),
    (("no space left",), ("no_space", "No hay espacio suficiente en el disco para descargar la sesión")),
    (("http error 404", "not found", "unavailable", "has been removed", "does not exist"),
     ("not_found", "La sesión no existe o se ha borrado")),
    (("please report this issue", "requested format is not available", "http error 403"), _OUTDATED),
    (("timed out", "name resolution", "connection", "unable to download"),
     ("unreachable", "No se ha podido conectar con la plataforma. Inténtalo de nuevo")),
)


@dataclass(frozen=True)
class SetInfo:
    platform: Platform
    external_id: str
    url: str
    title: str
    channel: str
    duration: float                 # segundos
    thumbnail_url: Optional[str] = None
    audio_bytes: Optional[int] = None   # tamaño que anuncia la plataforma
    # Puede traer el tracklist. None: no se ha consultado
    description: Optional[str] = None


class Downloader:
    def __init__(self, temp_dir: Path, command: Sequence[str] = (sys.executable, "-m", "yt_dlp"),
                 info_timeout: float = INFO_TIMEOUT_SECONDS,
                 free_bytes: Callable[[Path], int] = lambda path: shutil.disk_usage(path).free):
        self._temp_dir = temp_dir
        self._command = tuple(command)
        self._info_timeout = info_timeout
        self._free_bytes = free_bytes

    async def fetch_info(self, link: SetLink) -> SetInfo:
        """Datos de la sesión, sin descargar el audio."""
        command = (*self._command, *_OPTIONS, "--dump-single-json", "--", link.url)
        try:
            async with asyncio.timeout(self._info_timeout), running(command, self._temp_dir) as process:
                output, errors = await process.communicate()
        except TimeoutError:
            raise SourceError("unreachable", "La plataforma no responde. Inténtalo de nuevo") from None
        if process.returncode != 0:
            raise translate_error(errors.decode(errors="replace"))
        return _read_info(link, output)

    async def download(self, info: SetInfo, folder: Path, on_progress: Callable[[float], None]) -> Path:
        """Descarga el audio en `folder` e informa del avance, de 0 a 1.

        Quien llama se encarga de borrar la carpeta, también si falla.
        """
        folder.mkdir(parents=True, exist_ok=True)
        self._check_space(info, folder)
        command = (*self._command, *_OPTIONS, "--quiet", "--progress", "--newline",
                   "--progress-template", _PROGRESS_TEMPLATE,
                   "--output", str(folder / "audio.%(ext)s"), "--", info.url)
        async with running(command, self._temp_dir) as process:
            # Los errores se leen a la vez: si su tubería se llena, yt-dlp se para
            errors = asyncio.create_task(process.stderr.read())
            highest = 0.0
            try:
                async for line in process.stdout:
                    fraction = _read_progress(line)
                    if fraction is not None and fraction > highest:
                        highest = fraction
                        on_progress(fraction)
                error_text = (await errors).decode(errors="replace")
                await process.wait()
            finally:
                errors.cancel()
        if process.returncode != 0:
            raise translate_error(error_text)
        files = [path for path in folder.glob("audio.*") if path.suffix not in (".part", ".ytdl")]
        if len(files) != 1:
            raise SourceError(*_OUTDATED)
        return files[0]

    def _check_space(self, info: SetInfo, folder: Path) -> None:
        size = info.audio_bytes or int(info.duration * MAX_AUDIO_KBPS * 1000 / 8)
        # El doble, porque yt-dlp a veces reescribe el archivo al terminar
        if self._free_bytes(folder) < 2 * size + FREE_SPACE_MARGIN_BYTES:
            raise SourceError("no_space", "No hay espacio suficiente en el disco para descargar la sesión")


def check_duration(info: SetInfo, max_hours: float) -> None:
    """Rechaza las sesiones demasiado largas o más cortas que un fragmento."""
    if info.duration < CLIP_SECONDS:
        raise SourceError("too_short", f"La sesión es demasiado corta: tiene que durar al menos {CLIP_SECONDS} segundos")
    if info.duration > max_hours * 3600:
        raise SourceError("too_long", f"La sesión dura {_hours(info.duration / 3600)} y el máximo es "
                                      f"{_hours(max_hours)}")


def translate_error(output: str) -> SourceError:
    """Convierte la salida de errores de yt-dlp en un motivo para el usuario."""
    # Los avisos también mencionan cuentas y errores, pero no son la causa
    text = " ".join(line for line in output.splitlines() if line.startswith("ERROR:")).lower() or output.lower()
    for fragments, reason in _ERRORS:
        if any(fragment in text for fragment in fragments):
            return SourceError(*reason)
    return SourceError("platform_error", "La plataforma no permite descargar esta sesión")


def _read_info(link: SetLink, output: bytes) -> SetInfo:
    try:
        data = json.loads(output)
        if data.get("is_live") or data.get("live_status") in ("is_live", "is_upcoming", "post_live"):
            raise SourceError(*_LIVE)
        return SetInfo(
            platform=link.platform,
            external_id=str(data["id"]),
            url=link.url,
            title=data["title"],
            channel=data.get("channel") or data.get("uploader") or "",
            duration=float(data["duration"]),
            thumbnail_url=data.get("thumbnail"),
            audio_bytes=data.get("filesize") or data.get("filesize_approx"),
            description=(data.get("description") or "")[:MAX_DESCRIPTION_LENGTH],
        )
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise SourceError(*_OUTDATED) from error


def _read_progress(line: bytes) -> Optional[float]:
    try:
        progress = json.loads(line)
        # Si el audio llega en trozos, el tamaño total es una estimación que cambia
        # y haría retroceder el progreso: se cuentan los trozos
        if progress.get("fragment_count"):
            return min((progress.get("fragment_index") or 0) / progress["fragment_count"], 1.0)
        total = progress.get("total_bytes") or progress.get("total_bytes_estimate")
        return min(progress["downloaded_bytes"] / total, 1.0) if total else None
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def _hours(hours: float) -> str:
    """6.0 → "6 h"; 7.5 → "7 h 30 min"."""
    whole, minutes = divmod(round(hours * 60), 60)
    return f"{whole} h {minutes} min" if minutes else f"{whole} h"
