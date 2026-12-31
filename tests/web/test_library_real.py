"""Indexar música y reconocerla en una sesión, con Olaf y ffmpeg de verdad."""

import asyncio
import subprocess
import time

from fastapi.testclient import TestClient

from src.sources.audio import read_duration
from src.web.app import create_app
from src.web.settings import Settings
from tests.library.songs import write_song
from tests.web.fakes import FakeEngine, FakeSource, make_info


def record_set(target, first, second):
    """Una canción a su velocidad, detrás otra un 15 % acelerada y al final medio minuto de silencio."""
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(first), "-i", str(second), "-filter_complex",
                    "[1]asetrate=9200,aresample=8000[fast];[0][fast]concat=v=0:a=1,apad=pad_dur=30", str(target)],
                   check=True)


def add_silence(song):
    longer = song.with_name("silencio.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(song), "-af", "apad=pad_dur=20", str(longer)], check=True)
    longer.replace(song)


def test_a_set_with_your_own_music(tmp_path):
    settings = Settings(data_dir=tmp_path / "data", host_root=tmp_path / "host", music_dir="/Musica")
    music = settings.mounted_music_dir
    (music / "Sello").mkdir(parents=True)
    songs = [write_song(music / name, seed) for seed, name in
             enumerate(["01 - Uno - Primera (Extended Mix).wav", "Sello/B1. Dos - Segunda.wav", "Tres - Ausente.wav"])]
    add_silence(songs[2])
    (music / "roto.mp3").write_text("no es audio")
    record_set(tmp_path / "set.wav", *songs[:2])

    source, engine = FakeSource(tmp_path / "set.wav"), FakeEngine(lambda index: None)
    info = make_info("aaaaaaaaaaa", duration=asyncio.run(read_duration(source.audio)))
    source.infos[info.url] = info
    with TestClient(create_app(settings, source, {"shazam": engine}), base_url="http://localhost") as client:
        client.post("/api/library/update")
        while (library := client.get("/api/library").json())["update"]:
            time.sleep(0.05)
        assert (library["songs"], library["unreadable"], library["problem"]) == (3, 1, None)

        created = client.post("/api/sets", json={"url": info.url, "precision": "thorough"}).json()
        while (found := client.get(f"/api/sets/{created['id']}").json())["job"]["status"] != "completed":
            time.sleep(0.05)
    assert [(entry["artist"], entry["title"], entry["version"], entry["position"], entry["library_path"])
            for entry in found["entries"]] == [
        ("Uno", "Primera", "Extended Mix", 0, "01 - Uno - Primera (Extended Mix).wav"),
        ("Dos", "Segunda", "", 45, "Sello/B1. Dos - Segunda.wav")]
    assert engine.requests == 0
