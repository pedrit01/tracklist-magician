"""El índice, con el programa Olaf de verdad."""

import asyncio
import subprocess

import pytest

from src.library.olaf import FingerprintIndex, IndexFailure
from tests.library.songs import cut, write_song


@pytest.fixture(scope="module")
def songs(tmp_path_factory):
    """Tres canciones, por su número. Los nombres llevan lo que suele dar problemas."""
    folder = tmp_path_factory.mktemp("music")
    names = {7: "Ñu, \"el\" 'bueno' #1.wav", 8: "Dos  espacios .wav", 9: "Barra \\ y [corchetes].wav"}
    return {number: write_song(folder / name, seed=number) for number, name in names.items()}


@pytest.fixture
def index(tmp_path):
    return FingerprintIndex(tmp_path / "library", threads=2)


def store(index, files):
    stored = []
    asyncio.run(index.store(files, stored.append))
    return sorted(stored)


def search(index, *clips, speed=1):
    found = asyncio.run(index.search({clip: speed for clip in clips}))
    return [found[clip] for clip in clips]


def fake_olaf(folder, monkeypatch, script):
    """Pone otro programa en lugar de Olaf."""
    program = folder / "bin" / "olaf"
    program.parent.mkdir()
    program.write_text(f"#!/bin/sh\n{script}\n")
    program.chmod(0o755)
    monkeypatch.setenv("PATH", str(program.parent), prepend=":")


def test_recognizes_a_clip_and_where_it_is(index, songs, tmp_path):
    assert not index.exists
    assert store(index, songs) == [7, 8, 9]
    assert index.exists
    clips = [cut(songs[number], tmp_path / f"{number}.wav", start=10 + number) for number in (9, 7)]
    for hits, number in zip(search(index, *clips), (9, 7)):
        best = max(hits, key=lambda hit: hit.score)
        assert (best.file_id, best.offset, best.rate) == (
            number, pytest.approx(10 + number, abs=0.2), pytest.approx(1, abs=0.02))


def test_recognizes_a_sped_up_song_by_slowing_the_clip_down(index, songs, tmp_path):
    store(index, songs)
    clip = cut(songs[8], tmp_path / "clip.wav", start=15, played_at=1.2, slowed_to=0.88)
    best = max(search(index, clip, speed=0.88)[0], key=lambda hit: hit.score)
    # En cada segundo de la sesión suenan 1,2 de la canción
    assert (best.file_id, best.offset, best.rate) == (
        8, pytest.approx(15, abs=0.2), pytest.approx(1.2, abs=0.02))


def test_clip_without_matches(index, songs, tmp_path):
    store(index, songs)
    silence = tmp_path / "silence.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100", "-t", "12", str(silence)],
                   check=True)
    found, nothing = search(index, cut(songs[7], tmp_path / "clip.wav"), silence)
    assert found and not nothing


def test_nothing_to_search(index):
    assert asyncio.run(index.search({})) == {}


def test_unreadable_files_do_not_stop_the_rest(index, songs, tmp_path):
    text = tmp_path / "error: DatabaseOpenFailed.mp3"
    text.write_text("Esto no es una canción")
    empty = tmp_path / "vacío.flac"
    empty.touch()
    files = {1: text, 2: empty, 3: tmp_path / "no existe.wav", 7: songs[7]}
    assert store(index, files) == [7]


def test_storing_again_changes_nothing(index, songs, tmp_path):
    store(index, songs)
    assert store(index, songs) == [7, 8, 9]
    hits = search(index, cut(songs[7], tmp_path / "clip.wav"))[0]
    assert sum(hit.file_id == 7 and hit.score > 0.3 for hit in hits) == 1


def test_delete(index, songs, tmp_path):
    asyncio.run(index.delete([7]))      # aún no hay índice
    store(index, songs)
    asyncio.run(index.delete([7, 1234]))
    clips = [cut(songs[number], tmp_path / f"{number}.wav") for number in (7, 8)]
    deleted, kept = search(index, *clips)
    assert 7 not in {hit.file_id for hit in deleted}
    assert 8 in {hit.file_id for hit in kept}


def test_damaged_index(index, songs, tmp_path):
    store(index, songs)
    (tmp_path / "library" / "db" / "data.mdb").write_bytes(b"otra cosa" * 1000)
    clip = cut(songs[7], tmp_path / "clip.wav")
    for operation in (lambda: search(index, clip), lambda: store(index, songs),
                      lambda: asyncio.run(index.delete([7]))):
        with pytest.raises(IndexFailure, match="MDB_INVALID"):
            operation()


def test_without_space_no_file_is_to_blame(index, tmp_path, monkeypatch):
    # Lo que escribe Olaf con el disco lleno: también da por dañada una canción que está bien
    (tmp_path / "output.txt").write_text(
        '{"action":"store","file_index":1,"file_total":3,"audio_identifier":"1","internal_id":1}\n'
        "error: Failed to process /m/2.mp3: the audio is corrupt or incomplete\n"
        "error: sven index: MDB_SHORT_WRITE: Fewer bytes were written than requested\n"
        "error: Failed to process /m/3.mp3: error.DatabaseOpenFailed\n")
    fake_olaf(tmp_path, monkeypatch, f"cat '{tmp_path}/output.txt' >&2; exit 1")
    stored = []
    with pytest.raises(IndexFailure, match="MDB_SHORT_WRITE"):
        asyncio.run(index.store({1: tmp_path / "1.mp3"}, stored.append))
    assert stored == [1]


@pytest.mark.parametrize("line", ["error: Failed to process /m/3.mp3: error.DatabaseOpenFailed",
                                  "error: database folder '/data/library/db/' is not writable (error.AccessDenied)"])
def test_other_index_failures(index, tmp_path, monkeypatch, line):
    fake_olaf(tmp_path, monkeypatch, f'echo "{line}" >&2; exit 1')
    with pytest.raises(IndexFailure, match="Database|database"):
        store(index, {1: tmp_path / "1.mp3"})


def test_a_crash_is_a_failure(index, tmp_path, monkeypatch):
    fake_olaf(tmp_path, monkeypatch, "kill -SEGV $$")
    with pytest.raises(IndexFailure, match="-11"):
        store(index, {1: tmp_path / "1.mp3"})
    with pytest.raises(IndexFailure, match="-11"):
        search(index, tmp_path / "clip.wav")
