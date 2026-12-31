"""Recorrido de la carpeta, etiquetas y conversión, con ffmpeg de verdad."""

import asyncio
import os
import subprocess
import unicodedata

import pytest

from src.library import files
from src.library.files import AudioDetails, AudioFile, convert, find_audio, read_details
from src.library.olaf import FingerprintIndex
from tests.library.songs import SECONDS, write_song


@pytest.fixture(scope="module")
def song(tmp_path_factory):
    return write_song(tmp_path_factory.mktemp("song") / "song.wav", seed=1)


def encode(song, target, *options):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(song), *options, str(target)], check=True)
    return target


def details(path):
    return asyncio.run(read_details(path))


def create(folder, *paths):
    for path in paths:
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_bytes(b"audio")


def names(folder, excluded=()):
    return sorted(file.path for file in find_audio(folder, excluded))


# --- Recorrer la carpeta ------------------------------------------------------------

def test_finds_audio_in_every_folder(tmp_path):
    create(tmp_path, "suelta.mp3", "Sello/Disco/01 - Canción.FLAC", "Sello/portada.jpg", "lista.m3u", "sin extensión")
    os.utime(tmp_path / "suelta.mp3", (1000, 1234.9))
    assert names(tmp_path) == ["Sello/Disco/01 - Canción.FLAC", "suelta.mp3"]
    assert AudioFile("suelta.mp3", size=5, modified=1234) in find_audio(tmp_path)


def test_ignores_hidden_files(tmp_path):
    create(tmp_path, "cancion.mp3", "._cancion.mp3", ".Trashes/borrada.mp3")
    assert names(tmp_path) == ["cancion.mp3"]


def test_ignores_excluded_folders_at_any_level(tmp_path):
    create(tmp_path, "Samples/kick.wav", "Packs/samples/kick.wav", "Samples 2.wav", "Buena/kick.wav",
           unicodedata.normalize("NFD", "Edición/a.wav"))
    assert names(tmp_path, ["Samples", "edición"]) == ["Buena/kick.wav", "Samples 2.wav"]


def test_ignores_what_olaf_could_not_receive(tmp_path):
    create(tmp_path, "con\nsalto.mp3", "con\ttabulador.mp3", "normal.mp3")
    create(tmp_path, os.fsdecode(b"ilegible\xff.mp3"))
    assert names(tmp_path) == ["normal.mp3"]


def test_links_to_nothing_do_not_count(tmp_path):
    create(tmp_path, "real.mp3")
    (tmp_path / "roto.mp3").symlink_to("/no/existe.mp3")
    (tmp_path / "vuelta").symlink_to(tmp_path)
    assert names(tmp_path) == ["real.mp3"]


def test_a_folder_that_cannot_be_read_whole_is_an_error(tmp_path, monkeypatch):
    with pytest.raises(OSError):
        find_audio(tmp_path / "Musica")
    create(tmp_path, "a.mp3", "Sello/b.mp3")
    read_folder = os.scandir

    def disconnected(path):
        if path.endswith("Sello"):
            raise OSError(5, "Input/output error")
        return read_folder(path)

    monkeypatch.setattr(files.os, "scandir", disconnected)
    with pytest.raises(OSError, match="Input/output"):
        find_audio(tmp_path)


# --- Etiquetas y duración -------------------------------------------------------------

@pytest.mark.parametrize("extension", ["mp3", "flac", "wav", "m4a", "ogg"])
def test_reads_tags_and_duration(song, tmp_path, extension):
    codec = ["-c:a", "libvorbis"] if extension == "ogg" else []
    path = encode(song, tmp_path / f"a.{extension}", *codec, "-metadata", "ARTIST= Ñu ", "-metadata", "title=Uno; dos")
    result = details(path)
    assert (result.artist, result.title) == ("Ñu", "Uno; dos")
    assert result.duration == pytest.approx(SECONDS, abs=0.2) and result.is_song


def test_the_title_of_the_cover_is_not_the_song(song, tmp_path):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x64", "-frames:v", "1",
                    str(tmp_path / "cover.png")], check=True)
    path = encode(song, tmp_path / "a.mp3", "-i", str(tmp_path / "cover.png"), "-map", "0", "-map", "1",
                  "-disposition:v", "attached_pic", "-metadata:s:v", "title=Portada")
    assert details(path) == AudioDetails(pytest.approx(SECONDS, abs=0.2), "", "")


def test_unreadable_files_have_no_duration(tmp_path):
    create(tmp_path, "texto.mp3")
    assert details(tmp_path / "texto.mp3") == AudioDetails(None)
    assert details(tmp_path / "no existe.mp3") == AudioDetails(None)
    assert not AudioDetails(None).is_song


def test_a_picture_is_not_audio(tmp_path):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x64", "-frames:v", "1", "-f", "image2",
                    "-c:v", "png", str(tmp_path / "foto.mp3")], check=True)
    assert details(tmp_path / "foto.mp3") == AudioDetails(None)


@pytest.mark.parametrize("seconds, is_song", [(29.9, False), (30, True), (1200, True), (1200.5, False), (4440, False)])
def test_samples_and_mixes_are_not_songs(seconds, is_song):
    assert AudioDetails(seconds).is_song is is_song


# --- Conversión -----------------------------------------------------------------------

def test_converting_recovers_a_file_that_olaf_rejects(song, tmp_path):
    damaged = encode(song, tmp_path / "damaged.flac")
    content = bytearray(damaged.read_bytes())
    content[len(content) // 2:len(content) // 2 + 64] = bytes(64)
    damaged.write_bytes(content)
    index, stored = FingerprintIndex(tmp_path / "library", threads=1), []
    asyncio.run(index.store({1: damaged}, stored.append))
    assert not stored

    target = tmp_path / "converted.wav"
    assert asyncio.run(convert(damaged, target))
    assert details(target).is_song
    asyncio.run(index.store({1: target}, stored.append))
    assert stored == [1]


def test_converting_what_is_not_audio(tmp_path):
    create(tmp_path, "texto.mp3")
    assert not asyncio.run(convert(tmp_path / "texto.mp3", tmp_path / "a.wav"))
