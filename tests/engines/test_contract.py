"""Comportamiento que comparten todos los motores, contra un servidor local."""

import asyncio
import json
import subprocess
from pathlib import Path

import pytest
from aiohttp import web

from src.engines.base import EngineRateLimited, EngineUnavailable
from src.engines.http import EngineHttp
from src.engines.shazam import ShazamEngine

ANSWERS = Path(__file__).with_name("answers")


class LocalHttp(EngineHttp):
    """Envía las peticiones al servidor de la prueba en lugar de al servicio real."""

    def __init__(self, url):
        super().__init__()
        self._url = url

    async def request_json(self, method, url, **options):
        return await super().request_json(method, self._url, **options)


# Cada motor: cómo se crea y sus respuestas grabadas
ENGINES = [pytest.param(ShazamEngine, "shazam", id="shazam")]


@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    path = tmp_path_factory.mktemp("clip") / "clip.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anoisesrc=r=44100:a=0.3:seed=1", "-t", "12",
                    "-c:a", "pcm_s16le", str(path)], check=True)
    return path


def ask(create, clip, status=200, body="", headers=None):
    """Pregunta una vez al motor. Devuelve el resultado o la excepción, y las peticiones recibidas."""
    received = []

    async def answer(request):
        received.append(await request.read())
        return web.Response(status=status, body=body, headers=headers)

    async def run():
        app = web.Application()
        app.router.add_route("*", "/", answer)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        engine = create(LocalHttp(f"http://127.0.0.1:{runner.addresses[0][1]}/"))
        try:
            return await engine.recognize(clip)
        except Exception as error:
            return error
        finally:
            await engine.close()
            await runner.cleanup()

    return asyncio.run(run()), received


@pytest.mark.parametrize("create, name", ENGINES)
def test_recognized(create, name, clip):
    match, received = ask(create, clip, body=(ANSWERS / f"{name}_match.json").read_bytes())
    assert match.artist and match.title and match.track_id
    assert len(received) == 1


@pytest.mark.parametrize("create, name", ENGINES)
def test_not_recognized(create, name, clip):
    match, _ = ask(create, clip, body=(ANSWERS / f"{name}_no_match.json").read_bytes())
    assert match is None


@pytest.mark.parametrize("create, name", ENGINES)
def test_too_many_requests_is_not_repeated(create, name, clip):
    error, received = ask(create, clip, status=429, headers={"Retry-After": "7"})
    assert isinstance(error, EngineRateLimited)
    assert error.retry_after == 7
    assert len(received) == 1


@pytest.mark.parametrize("create, name", ENGINES)
@pytest.mark.parametrize("status, body", [
    (500, ""), (503, ""), (404, "{}"), (200, "<html>"), (200, "[]"), (200, json.dumps({"track": {"key": "1"}})),
])
def test_failures_are_not_the_same_as_not_recognized(create, name, clip, status, body):
    error, received = ask(create, clip, status=status, body=body)
    assert isinstance(error, EngineUnavailable)
    assert len(received) == 1


@pytest.mark.parametrize("create, name", ENGINES)
def test_service_down(create, name, clip):
    async def run():
        engine = create(LocalHttp("http://127.0.0.1:9/"))
        try:
            await engine.recognize(clip)
        finally:
            await engine.close()

    with pytest.raises(EngineUnavailable):
        asyncio.run(run())
