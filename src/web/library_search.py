"""
Canciones de la biblioteca que suenan en una sesión.
"""

import shutil
from itertools import batched, product
from pathlib import Path
from typing import Callable, Collection

from src.core.library_runs import Hit, find_songs
from src.core.models import Match
from src.core.sampling import ORIGINAL_SPEED
from src.library.olaf import FingerprintIndex
from src.process import in_parallel
from src.sources.audio import extract_clip, has_sound
from src.web.library_files import LibraryFiles

# Olaf admite alrededor de un 10 % de diferencia con cada una, y los DJ aceleran hasta un 20 %
SPEEDS = (ORIGINAL_SPEED, 0.88)
# Fragmentos de cada tanda, que es cada cuánto se informa del avance
POSITIONS_AT_ONCE = 16
CUTS_AT_ONCE = 4


class LibrarySearch:
    """Recuerda a qué se parece cada fragmento de una pasada a la siguiente: un
    fragmento intermedio puede confirmar otro que por sí solo no bastaba."""

    def __init__(self, files: LibraryFiles, index: FingerprintIndex, audio: Path):
        self._files = files
        self._index = index
        self._audio = audio
        self._hits: dict[int, list[Hit]] = {}

    async def find(self, positions: Collection[int], on_progress: Callable[[float], None]) -> dict[int, Match]:
        """Canciones reconocidas, por su posición, contando los fragmentos buscados antes."""
        done = 0
        for some in batched(positions, POSITIONS_AT_ONCE):
            self._hits |= await self._search(some)
            done += len(some)
            on_progress(done / len(positions))
        songs = self._files.songs({hit.file_id for hits in self._hits.values() for hit in hits})
        # Olaf puede dar alguna que se acaba de quitar
        hits = {position: [hit for hit in found if hit.file_id in songs] for position, found in self._hits.items()}
        playing = find_songs(hits, {file_id: song.title for file_id, song in songs.items()})
        return {position: songs[file_id] for position, file_id in playing.items()}

    async def _search(self, positions: Collection[int]) -> dict[int, list[Hit]]:
        folder = self._audio.with_name("clips")
        clips = {folder / f"{position}-{speed}.wav": (position, speed) for position, speed in product(positions, SPEEDS)}

        async def cut(path: Path) -> None:
            position, speed = clips[path]
            await extract_clip(self._audio, position, path, speed)

        folder.mkdir(exist_ok=True)
        try:
            await in_parallel(cut, clips, CUTS_AT_ONCE)
            found = await self._index.search(
                {path: speed for path, (_, speed) in clips.items() if has_sound(path)})
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        hits: dict[int, list[Hit]] = {position: [] for position in positions}
        for path, hits_of_clip in found.items():
            position, _ = clips[path]
            hits[position] += hits_of_clip
        return hits
