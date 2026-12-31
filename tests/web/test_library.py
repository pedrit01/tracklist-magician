"""Crear el índice de la música y ponerlo al día, con un índice y unos archivos simulados."""

import asyncio
import os
import shutil
import time
from contextlib import asynccontextmanager

import pytest

from src.core.models import Match
from src.library.olaf import IndexFailure
from src.web import library
from src.web.database import Database
from src.web.errors import ApiError
from src.web.library import Library, UpdateProgress
from src.web.library_files import LibraryFiles
from src.web.settings import Settings
from tests.web.fakes import WEAK_SCORE, FakeIndex


@pytest.fixture(autouse=True)
def fake_files(fast_files):
    pass


class Bench:
    """Una carpeta de música y su biblioteca, con atajos para los tests."""

    def __init__(self, folder):
        self.settings = Settings(data_dir=folder / "data", host_root=folder / "host", music_dir="/Disco/Musica",
                                 music_exclude="Samples")
        self.music = self.settings.mounted_music_dir
        self.settings.data_dir.mkdir()
        self.database = Database(self.settings.database_path)
        self.index = FakeIndex()
        self.restart()

    def restart(self):
        self.library = Library(LibraryFiles(self.database), self.index, self.settings)
        self.library.start()

    def add_music(self, *names, content="300||", when=1000):
        for name in names:
            path = self.music / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
            os.utime(path, (when, when))

    def disconnect(self):
        """Quita el disco. Con `connect` vuelve, con todo lo que tenía."""
        (self.settings.host_root / "Disco").rename(self.settings.host_root / "Fuera")

    def connect(self):
        (self.settings.host_root / "Fuera").rename(self.settings.host_root / "Disco")

    async def update(self):
        """Actualiza y devuelve cómo queda."""
        self.library.update()
        return await self.finish()

    async def finish(self):
        async with asyncio.timeout(10):
            while (status := await self.library.status()).update:
                await asyncio.sleep(0.01)
        return status

    async def pause_at(self, name):
        """Empieza a actualizar y se detiene justo antes de indexar ese archivo."""
        self.index.pause_at = name
        self.library.update()
        async with asyncio.timeout(10):
            await self.index.paused.wait()
        self.index.pause_at = None


@pytest.fixture
def run(tmp_path):
    @asynccontextmanager
    async def started():
        bench = Bench(tmp_path)
        try:
            yield bench
        finally:
            await bench.library.stop()
            bench.database.close()

    def execute(test):
        async def body():
            async with started() as bench:
                await test(bench)
        asyncio.run(body())
    return execute


def counts(status):
    return status.songs, status.pending, status.skipped, status.unreadable


# --- Crear el índice ------------------------------------------------------------------------

def test_first_time(run):
    async def test(bench):
        before = await bench.library.status()
        assert (before.folder, before.is_available, before.updated_at) == ("/Disco/Musica", False, None)

        bench.add_music("a.mp3", "Sello/b.flac", "Samples/kick.wav", "Packs/samples/kick.wav")
        status = await bench.update()
        assert counts(status) == (2, 0, 0, 0)
        assert status.is_available and status.updated_at and status.problem is None
        assert sorted(bench.index.stored) == ["a.mp3", "b.flac"]
    run(test)


def test_without_a_folder(tmp_path):
    async def test():
        settings = Settings(data_dir=tmp_path)
        music = Library(LibraryFiles(Database(settings.database_path)), FakeIndex(), settings)
        music.start()
        status = await music.status()
        assert (status.folder, status.is_available, status.songs) == (None, False, 0)
        assert music.search_in(tmp_path / "audio.wav") is None
        with pytest.raises(ApiError) as error:
            music.update()
        assert (error.value.status, error.value.code) == (409, "library_not_configured")
    asyncio.run(test())


def test_only_one_update_at_a_time(run):
    async def test(bench):
        bench.add_music("a.mp3", "b.mp3")
        await bench.pause_at("a.mp3")
        with pytest.raises(ApiError) as error:
            bench.library.update()
        assert (error.value.status, error.value.code) == (409, "library_busy")
        bench.index.gate.set()
        assert counts(await bench.finish()) == (2, 0, 0, 0)
    run(test)


def test_progress(run):
    async def test(bench):
        bench.add_music("a.mp3")
        bench.library.update()
        # Mientras recorre la carpeta aún no se sabe cuántos hay
        assert (await bench.library.status()).update.files_total is None
        await bench.finish()

        bench.add_music("b.mp3", "c.mp3")
        bench.add_music("kick.wav", content="2||")
        await bench.pause_at("b.mp3")
        update = (await bench.library.status()).update
        assert update.files_total == 3      # solo los nuevos
        assert update.files_done == len(bench.index.stored)      # la muestra, y lo que haya antes de b.mp3
        bench.index.gate.set()
        await bench.finish()
    run(test)


def test_time_left(monkeypatch):
    now = time.monotonic()
    progress = UpdateProgress(files_done=7000, files_total=28000, started=now - 1800)
    monkeypatch.setattr(library.time, "monotonic", lambda: now)
    assert progress.seconds_left == 5400
    assert UpdateProgress(files_done=5, files_total=100, started=now - 3).seconds_left is None     # aún no es fiable
    assert UpdateProgress(files_done=0, files_total=100, started=now - 60).seconds_left is None


# --- Poner al día ----------------------------------------------------------------------------

def test_without_changes_nothing_is_done_again(run):
    async def test(bench):
        bench.add_music("a.mp3", "b.mp3")
        bench.add_music("roto.mp3", content="no es audio")
        bench.add_music("mezcla.mp3", content="4440||")
        first = await bench.update()
        assert counts(first) == (2, 0, 1, 1)
        stored = list(bench.index.stored)
        assert counts(await bench.update()) == (2, 0, 1, 1)
        assert bench.index.stored == stored and bench.index.deleted == []
    run(test)


def test_only_new_files_are_indexed(run):
    async def test(bench):
        bench.add_music("a.mp3")
        await bench.update()
        bench.add_music("b.mp3")
        assert (await bench.update()).songs == 2
        assert bench.index.stored == ["a.mp3", "b.mp3"]
    run(test)


@pytest.mark.parametrize("change", [{"content": "301||x"}, {"when": 2000}])
def test_a_file_that_changes_is_indexed_again(run, change):
    async def test(bench):
        bench.add_music("a.mp3", "b.mp3")
        await bench.update()
        old = next(number for number, name in bench.index.songs.items() if name == "a.mp3")
        bench.add_music("a.mp3", **change)
        assert counts(await bench.update()) == (2, 0, 0, 0)
        assert bench.index.deleted == [old]
        # Con otro número: el anterior no se reutiliza
        assert max(bench.index.songs) > 2 and old not in bench.index.songs
    run(test)


def test_deleted_files_leave_the_index(run):
    async def test(bench):
        bench.add_music("a.mp3", "b.mp3")
        await bench.update()
        (bench.music / "a.mp3").unlink()
        assert counts(await bench.update()) == (1, 0, 0, 0)
        assert list(bench.index.songs.values()) == ["b.mp3"]
    run(test)


@pytest.mark.parametrize("is_connected", [False, True])
def test_a_folder_without_music_removes_nothing(run, is_connected):
    async def test(bench):
        bench.add_music("a.mp3")
        done = await bench.update()
        bench.disconnect()
        if is_connected:
            bench.music.mkdir(parents=True)
        status = await bench.update()
        assert counts(status) == (1, 0, 0, 0)
        assert (status.problem.code, status.updated_at) == ("folder_unavailable", done.updated_at)
        assert "/Disco/Musica" in status.problem.message
        assert bench.index.deleted == []
    run(test)


# --- Interrupciones ---------------------------------------------------------------------------

def test_cancel_and_continue(run):
    async def test(bench):
        names = [f"{number}.mp3" for number in range(5)]
        bench.add_music(*names)
        await bench.update()                # así se sabe en qué orden se indexan
        order = list(bench.index.stored)
        bench.index.songs.clear()
        bench.index.stored.clear()
        bench.restart()

        await bench.pause_at(order[3])
        started = time.monotonic()
        await bench.library.cancel()
        assert time.monotonic() - started < 1
        status = await bench.library.status()
        assert counts(status) == (3, 2, 0, 0)
        assert status.update is None and status.problem is None
        with pytest.raises(ApiError) as error:
            await bench.library.cancel()
        assert (error.value.status, error.value.code) == (409, "library_idle")

        bench.index.stored.clear()
        assert counts(await bench.update()) == (5, 0, 0, 0)
        assert bench.index.stored == order[3:]
    run(test)


def test_continue_after_a_restart(run):
    async def test(bench):
        bench.add_music("a.mp3", "b.mp3", "c.mp3")
        await bench.pause_at("b.mp3")
        await bench.library.stop()
        done = bench.index.stored.copy()
        bench.restart()
        status = await bench.library.status()
        assert (status.songs, status.pending, status.updated_at) == (len(done), 3 - len(done), None)
        assert counts(await bench.update()) == (3, 0, 0, 0)
        assert sorted(bench.index.stored) == ["a.mp3", "b.mp3", "c.mp3"]    # ninguno dos veces
    run(test)


def test_disconnecting_the_disk_blames_no_file(run):
    async def test(bench):
        bench.add_music("a.mp3", "b.mp3", "c.mp3")
        await bench.pause_at("b.mp3")
        already = len(bench.index.stored)
        bench.disconnect()
        bench.index.gate.set()
        status = await bench.finish()
        assert (status.problem.code, status.updated_at) == ("folder_unavailable", None)
        assert counts(status) == (already, 3 - already, 0, 0)

        bench.connect()
        status = await bench.update()
        assert counts(status) == (3, 0, 0, 0) and status.problem is None
    run(test)


def test_disconnecting_the_disk_while_converting(run, monkeypatch):
    async def test(bench):
        bench.add_music("a.mp3", content="dañado300||")
        convert = library.convert

        async def disconnect(path, target):
            bench.disconnect()
            return await convert(path, target)

        monkeypatch.setattr(library, "convert", disconnect)
        status = await bench.update()
        assert (status.problem.code, counts(status)) == ("folder_unavailable", (0, 1, 0, 0))

        monkeypatch.setattr(library, "convert", convert)
        bench.connect()
        assert counts(await bench.update()) == (1, 0, 0, 0)
    run(test)


def test_without_space(run, monkeypatch):
    async def test(bench):
        bench.add_music("a.mp3")
        free = 10 ** 6
        monkeypatch.setattr(library.shutil, "disk_usage", lambda path: shutil._ntuple_diskusage(10 ** 9, 0, free))
        status = await bench.update()
        assert (status.problem.code, counts(status)) == ("no_space", (0, 1, 0, 0))
        assert bench.index.stored == []
        free = 10 ** 12
        assert counts(await bench.update()) == (1, 0, 0, 0)
    run(test)


def test_index_failure(run):
    async def test(bench):
        bench.add_music("a.mp3", "b.mp3")
        bench.index.error = IndexFailure("error: sven index: MDB_INVALID: File is not an LMDB file")
        status = await bench.update()
        assert (status.problem.code, counts(status)) == ("index_failure", (0, 2, 0, 0))
        assert "MDB" not in status.problem.message
        bench.index.error = None
        assert counts(await bench.update()) == (2, 0, 0, 0)
    run(test)


def test_unexpected_failure(run):
    async def test(bench):
        bench.add_music("a.mp3")
        bench.index.error = ZeroDivisionError()
        status = await bench.update()
        assert (status.problem.code, counts(status)) == ("internal_error", (0, 1, 0, 0))
    run(test)


@pytest.mark.parametrize("restarts", [True, False])
def test_deleted_index(run, restarts):
    async def test(bench):
        bench.add_music("a.mp3", "b.mp3")
        bench.add_music("corta.mp3", content="3||")
        await bench.update()
        bench.index.songs.clear()
        if restarts:
            bench.restart()
            assert counts(await bench.library.status()) == (0, 2, 1, 0)
        assert counts(await bench.update()) == (2, 0, 1, 0)
        assert len(bench.index.songs) == 2
    run(test)


# --- Archivos que no se indexan ------------------------------------------------------------------

def test_samples_and_mixes_are_left_out(run):
    async def test(bench):
        bench.add_music("a.mp3")
        bench.add_music("kick.wav", content="2||")
        bench.add_music("mezcla.flac", content="4440||")
        assert counts(await bench.update()) == (1, 0, 2, 0)
        assert bench.index.stored == ["a.mp3"]
    run(test)


def test_unreadable_files(run):
    async def test(bench):
        bench.add_music("Sello/buena.mp3")
        bench.add_music("Sello/texto.mp3", "Sello/arte.mp3", content="no es audio")
        assert counts(await bench.update()) == (1, 0, 0, 2)
        assert bench.library.unreadable_paths() == ["Sello/arte.mp3", "Sello/texto.mp3"]
        # Vuelve a probar el que se ha arreglado
        bench.add_music("Sello/texto.mp3", when=2000)
        assert counts(await bench.update()) == (2, 0, 0, 1)
    run(test)


@pytest.mark.parametrize("how", ["rechazado por Olaf", "ilegible para ffprobe", "resulta ser una muestra"])
def test_damaged_files_are_converted(run, how):
    async def test(bench):
        content = {"rechazado por Olaf": "300|Ñu|Uno", "ilegible para ffprobe": "dañado300|Ñu|Uno",
                   "resulta ser una muestra": "dañado3|Ñu|Uno"}[how]
        bench.add_music("Sello/a.mp3", content=content)
        bench.index.rejected = {"a.mp3"}
        status = await bench.update()
        if how == "resulta ser una muestra":
            assert counts(status) == (0, 0, 1, 0)
        else:
            assert counts(status) == (1, 0, 0, 0)
            (number, name), = bench.index.songs.items()
            assert name == f"{number}.wav"
            song = Match(artist="Ñu", title="Uno", library_path="Sello/a.mp3")
            assert LibraryFiles(bench.database).songs([number]) == {number: song}
        assert list(bench.settings.temp_dir.iterdir()) == []
    run(test)


# --- Buscar ------------------------------------------------------------------------------------------

@pytest.fixture
def audio_copy(tmp_path):
    path = tmp_path / "job" / "audio.wav"
    path.parent.mkdir()
    path.touch()
    return path


def test_search(run, fast_clips, audio_copy):
    async def test(bench):
        assert bench.library.search_in(audio_copy) is None      # aún no hay canciones
        bench.add_music("Sello/01 - Sylver - Forgiven.mp3", content="300|Sylver|Forgiven (Extended Mix)")
        await bench.update()
        bench.disconnect()      # para buscar no hace falta el disco

        name, progress = "01 - Sylver - Forgiven.mp3", []
        bench.index.sounds = {(0, 1.0): [(name, WEAK_SCORE, 60)], (60, 0.88): [(name, WEAK_SCORE, 120)],
                              (90, 1.0): [(name, WEAK_SCORE, 10)]}
        found = await bench.library.search_in(audio_copy).find(range(0, 600, 30), progress.append)
        song = Match("Sylver", "Forgiven (Extended Mix)", library_path="Sello/01 - Sylver - Forgiven.mp3")
        assert found == {0: song, 30: song, 60: song}
        assert progress == [0.8, 1]
        assert list(audio_copy.parent.iterdir()) == [audio_copy]
    run(test)


def test_a_later_search_completes_the_previous_one(run, fast_clips, audio_copy):
    async def test(bench):
        bench.add_music("a.mp3", content="300|A|Uno")
        await bench.update()
        bench.index.sounds = {(30, 1.0): [("a.mp3", WEAK_SCORE, 30)], (45, 1.0): [("a.mp3", WEAK_SCORE, 45)]}
        search = bench.library.search_in(audio_copy)
        assert await search.find([0, 30, 60], lambda fraction: None) == {}
        assert sorted(await search.find([15, 45], lambda fraction: None)) == [30, 45]
    run(test)


def test_songs_being_removed_are_not_found(run, fast_clips, audio_copy):
    async def test(bench):
        bench.add_music("a.mp3", "b.mp3")
        await bench.update()
        bench.index.sounds = {(0, 1.0): [("a.mp3", 0.9, 0)]}
        with bench.database.transaction() as connection:
            connection.execute("DELETE FROM library_files WHERE path = 'a.mp3'")
        assert await bench.library.search_in(audio_copy).find([0], lambda fraction: None) == {}
    run(test)
