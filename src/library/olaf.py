"""
Índice de la música del usuario, con el programa Olaf: https://github.com/JorenSix/Olaf

Olaf saca una huella del sonido de cada canción y dice a cuáles se parece un
fragmento, aunque el DJ lo haya acelerado o mezclado con otra.
"""

import json
import os
import re
from itertools import batched
from pathlib import Path
from typing import Callable, Collection, Iterator, Mapping, Optional

from src.core.library_runs import Hit
from src.process import running

# Se dejan libres para que el equipo se pueda seguir usando
FREE_PROCESSORS = 2
# Los argumentos de un programa tienen un límite de tamaño
DELETED_AT_ONCE = 1000

# Lo que no se refiere a un archivo es un fallo del índice: está dañado, no queda
# espacio… Entonces Olaf también da por dañados archivos que están bien
_INDEX_FAILURE = re.compile(r"^error: (?!Failed to process )|: error\.Database\w+$")


class IndexFailure(Exception):
    """El índice no se puede leer o escribir. El mensaje es de Olaf, para los registros."""


class FingerprintIndex:
    """Canciones con un número que elige quien las añade."""

    def __init__(self, folder: Path, threads: Optional[int] = None):
        self._folder = folder
        self._threads = str(threads or max(1, (os.process_cpu_count() or 1) - FREE_PROCESSORS))

    @property
    def exists(self) -> bool:
        return (self._folder / "db" / "data.mdb").is_file()

    async def store(self, files: Mapping[int, Path], on_stored: Callable[[int], None]) -> None:
        """Añade canciones y avisa de cada una en cuanto está en el índice.

        De las que no puede leer no avisa. Añadir otra vez la misma no hace nada.
        """
        if not files:
            return
        self._folder.mkdir(parents=True, exist_ok=True)
        listing = self._folder / "to-store.txt"
        listing.write_text("".join(f"{file_id}\t{path}\n" for file_id, path in files.items()), encoding="utf-8")
        async with self._olaf("store", "--threads", self._threads, "--format", "json", str(listing),
                              in_background=True) as process:
            # Lo escribe todo en la salida de errores, mezclado con los avisos de ffmpeg
            async for line in process.stderr:
                text = line.decode(errors="replace").rstrip()
                _check(text)
                if text.startswith("{"):
                    on_stored(int(json.loads(text)["audio_identifier"]))
            await process.wait()
        # Con 1 termina también si no ha podido leer algún archivo
        if process.returncode not in (0, 1):
            raise IndexFailure(f"Olaf ha terminado con el código {process.returncode}")

    async def delete(self, file_ids: Collection[int]) -> None:
        """Quita canciones. No importa que alguna no esté."""
        if self.exists:
            for some in batched(file_ids, DELETED_AT_ONCE):
                await self._run("delete", "--id", *map(str, some), in_background=True)

    async def search(self, clips: Mapping[Path, float]) -> dict[Path, list[Hit]]:
        """Canciones a las que se parece cada fragmento.

        Args:
            clips: audio de cada fragmento, y velocidad a la que se ha puesto.
        """
        if not clips:
            return {}
        output = await self._run("query", "--threads", self._threads, "--format", "json", *map(str, clips))
        matches = {Path(answer["query_path"]): answer["matches"] for answer in _read_answers(output)}
        return {clip: [_hit(match, speed) for match in matches[clip]] for clip, speed in clips.items()}

    async def _run(self, *arguments: str, in_background: bool = False) -> str:
        async with self._olaf(*arguments, in_background=in_background) as process:
            output, errors = await process.communicate()
        for line in errors.decode(errors="replace").splitlines():
            _check(line)
        if process.returncode != 0:
            raise IndexFailure(f"Olaf ha terminado con el código {process.returncode}")
        return output.decode()

    def _olaf(self, *arguments: str, in_background: bool):
        self._write_settings()
        priority = ("nice", "-n", "19") if in_background else ()
        return running((*priority, "olaf", *arguments), home=self._folder)

    def _write_settings(self) -> None:
        """Olaf lee su configuración de la carpeta personal, que aquí es la del índice."""
        path = self._folder / ".olaf" / "olaf_config.json"
        # `sven` son los ajustes que toleran cambios de velocidad
        settings = json.dumps({"preset": "sven", "db_folder": f"{self._folder}/db/",
                               "cache_folder": f"{self._folder}/cache/"})
        # Solo si cambia: otro Olaf la puede estar leyendo
        if not path.is_file() or path.read_text() != settings:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(settings)


def _check(line: str) -> None:
    if _INDEX_FAILURE.search(line):
        raise IndexFailure(line)


def _read_answers(output: str) -> Iterator[dict]:
    """Una respuesta por fragmento, una detrás de otra y sin orden."""
    decoder = json.JSONDecoder()
    start = output.find("{")
    while start >= 0:
        answer, end = decoder.raw_decode(output, start)
        yield answer
        start = output.find("{", end)


def _hit(match: dict, speed: float) -> Hit:
    factor = match["time_factor"]    # segundos de la canción por cada uno del fragmento
    return Hit(file_id=match["match_identifier"], score=match["score"],
               offset=match["reference_start"] - match["query_start"] * factor, rate=factor / speed)
