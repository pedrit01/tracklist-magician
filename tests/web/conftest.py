import subprocess

import pytest
from fastapi.testclient import TestClient

from src.web.app import create_app
from src.web.settings import Settings
from src.web.library_files import LibraryFiles
from tests.web.fakes import (FakeEngine, FakeIndex, FakeSource, add_library_song, convert_fake, make_info,
                             read_fake_details, write_fake_clip)


@pytest.fixture(scope="session")
def audio(tmp_path_factory):
    """Cinco minutos de un tono."""
    path = tmp_path_factory.mktemp("audio") / "audio.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=sample_rate=8000:duration=300", str(path)],
                   check=True)
    return path


@pytest.fixture
def fast_clips(monkeypatch):
    """Sustituye el corte del audio, que ya se prueba aparte."""
    for module in ("src.web.jobs", "src.web.library_search"):
        monkeypatch.setattr(f"{module}.extract_clip", write_fake_clip)
        monkeypatch.setattr(f"{module}.has_sound", lambda clip: True)


@pytest.fixture
def fast_files(monkeypatch):
    """Sustituye la lectura de la música, que ya se prueba aparte. Cómo se escribe cada archivo: `read_fake_details`."""
    monkeypatch.setattr("src.web.library.read_details", read_fake_details)
    monkeypatch.setattr("src.web.library.convert", convert_fake)


class Api:
    """La aplicación en marcha, con descarga, motor y biblioteca simulados."""

    def __init__(self, client, source, engine, index):
        self.client = client
        self.source = source
        self.engine = engine
        self.index = index
        self.services = client.app.state.services

    def in_loop(self, function, *args):
        """Ejecuta algo donde vive la aplicación: SQLite y asyncio no admiten otro hilo."""
        async def call():
            return function(*args)
        return self.client.portal.call(call)

    def publish(self, external_id="aaaaaaaaaaa", **changes):
        """Hace que la plataforma conozca una sesión y devuelve su enlace."""
        info = make_info(external_id, **changes)
        self.source.infos[info.url] = info
        return info.url

    def own(self, path, artist, title):
        """Pone una canción en la biblioteca, ya indexada."""
        self.in_loop(lambda: add_library_song(LibraryFiles(self.services.store._database), self.index, path, artist, title))

    def wait(self, job_id):
        """Espera a que termine un análisis y devuelve su último estado."""
        async def last():
            return [snapshot.job async for snapshot in self.services.jobs.follow(job_id)][-1]
        return self.client.portal.call(last)

    def wait_until_paused(self):
        self.client.portal.call(self.engine.paused.wait)

    def resume(self):
        self.engine.pause_at = None
        self.in_loop(self.engine.gate.set)

    def analyzed_set(self, external_id="aaaaaaaaaaa", **changes):
        """Crea una sesión y espera a su tracklist."""
        created = self.client.post("/api/sets", json={"url": self.publish(external_id, **changes)}).json()
        self.wait(created["job"]["id"])
        return self.client.get(f"/api/sets/{created['id']}").json()


@pytest.fixture
def start_api(tmp_path, audio, fast_clips):
    """Arranca la aplicación con la configuración indicada."""
    open_clients = []

    def start(**settings):
        source, engine, index = FakeSource(audio), FakeEngine(), FakeIndex()
        settings = {"data_dir": tmp_path / "data", "host_root": tmp_path / "host", **settings}
        app = create_app(Settings(**settings), source, {"shazam": engine}, index)
        client = TestClient(app, base_url="http://localhost")
        client.__enter__()
        open_clients.append(client)
        return Api(client, source, engine, index)

    yield start
    for client in open_clients:
        client.__exit__(None, None, None)


@pytest.fixture
def api(start_api):
    return start_api()
