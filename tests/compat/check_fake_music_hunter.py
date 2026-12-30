"""
Comprueba que fake-music-hunter (FMH) entiende los archivos exportados, con su lector real.

Los dos proyectos llaman `src` a su código, así que son dos pasos, cada uno en
su contenedor. FMH se monta en solo lectura:

    docker run --rm -v "$PWD":/app -v tlm-compat:/out tlm-dev \\
        python -m tests.compat.check_fake_music_hunter export /out
    docker run --rm -v "$PWD/tests/compat":/check:ro -v "$PWD/../fake-music-hunter":/fmh:ro -v tlm-compat:/out \\
        -w /fmh tlm-dev python /check/check_fake_music_hunter.py read /out
    docker volume rm tlm-compat
"""

import json
import sys
from pathlib import Path

# (título de la sesión, nombre de la lista esperado en el XLSX)
SETS = [
    ("Thunderdome 2019", "Thunderdome 2019"),
    ("Angerfist / Defqon 2019", "Angerfist - Defqon 2019"),
    ("Fred again.. | Boiler Room: London", "Fred again.. | Boiler Room: London"),
    ("=1+1", "=1+1"),
]
# (artista, título, versión)
SONGS = [
    ("Bossma 7", "Heroes", "DJ Juanma Remix"),
    ("Ñu; \"y\" compañía", "Canción Mágica", ""),
    ("", "Sin artista", "VIP"),
    ("Bossma 7", "Heroes", "DJ Juanma Remix"),
    ("-M-", "=1+1", "+1 Mix"),
]


def export(folder: Path) -> None:
    from src.core.exporters import ExportEntry, file_name, to_csv, to_xlsx
    from src.core.models import Confidence, EntryKind

    url = "https://www.youtube.com/watch?v=x"
    entries = [ExportEntry(EntryKind.TRACK, 60 * index, url, *song, Confidence.SURE)
               for index, song in enumerate(SONGS)]
    entries.insert(2, ExportEntry(EntryKind.UNIDENTIFIED, 90, url))
    files = []
    for title, list_name in SETS:
        for extension, write in (("csv", to_csv), ("xlsx", to_xlsx)):
            name = file_name(title, extension)
            (folder / name).write_bytes(write(title, entries))
            files.append((name, list_name if extension == "xlsx" else name.removesuffix(".csv")))
    (folder / "expected.json").write_text(json.dumps({"files": files, "songs": SONGS}))


def read(folder: Path) -> None:
    sys.path.insert(0, str(Path.cwd()))
    from src.tracklists.normalize import fold
    from src.tracklists.reader import read_tracklists

    expected = json.loads((folder / "expected.json").read_text())
    for name, list_name in expected["files"]:
        tracklists = read_tracklists(name, (folder / name).read_bytes())
        assert len(tracklists) == 1, name
        tracklist = tracklists[0]
        mapping = tracklist.mapping
        columns = [tracklist.columns[index] for index in (mapping.artist, mapping.title, mapping.version)]
        assert columns == ["Artista", "Título", "Versión"], (name, columns)
        assert (tracklist.name, tracklist.ignored_rows) == (list_name, 0), (name, tracklist.name)
        # FMH compara con fold(), que quita el apóstrofo que protege de las fórmulas en el CSV
        songs = [[fold(text) for text in (track.artist, track.title, track.version)] for track in tracklist.tracks]
        assert songs == [[fold(text) for text in song] for song in expected["songs"]], (name, songs)
        print(f"Correcto: {name} → lista \"{tracklist.name}\", {len(songs)} canciones")


if __name__ == "__main__":
    {"export": export, "read": read}[sys.argv[1]](Path(sys.argv[2]))
