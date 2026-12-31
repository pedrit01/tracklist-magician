import asyncio
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from pathlib import Path

import pytest

from src.core.models import Match
from src.engines.base import EngineAuthError, EngineRateLimited, EngineUnavailable
from src.engines.http import read_retry_after
from src.engines.pacing import PacedEngine
from tests.engines.scripted import ScriptedEngine

SONG = Match("Artista", "Tema")
CLIP = Path("clip.wav")


class FakeTime:
    """Reloj que solo avanza al dormir."""

    def __init__(self):
        self.now = 1000.0
        self.sleeps = []

    async def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


def limited(retry_after=None):
    return EngineRateLimited("límite", retry_after)


def recognize(script, times=1, interval=0.0, jitter=0.0):
    """Reconoce varias veces. Devuelve los resultados, las esperas, los avisos y las peticiones."""
    engine, time, notices = ScriptedEngine(script), FakeTime(), []
    paced = PacedEngine(engine, interval, clock=lambda: time.now, sleep=time.sleep, jitter=lambda: jitter)
    results = []

    async def run():
        for _ in range(times):
            try:
                results.append(await paced.recognize(CLIP, notices.append))
            except Exception as error:
                results.append(error)

    asyncio.run(run())
    return results, time.sleeps, notices, len(engine.clips)


def test_requests_are_spaced():
    results, sleeps, _, _ = recognize([SONG, None, SONG], times=3, interval=1.5)
    assert results == [SONG, None, SONG]
    assert sleeps == [1.5, 1.5]


def test_no_wait_if_enough_time_has_passed():
    engine, time = ScriptedEngine([SONG, SONG]), FakeTime()
    paced = PacedEngine(engine, 1.5, clock=lambda: time.now, sleep=time.sleep)

    async def run():
        await paced.recognize(CLIP)
        time.now += 1
        await paced.recognize(CLIP)

    asyncio.run(run())
    assert time.sleeps == [0.5]


def test_one_request_at_a_time():
    active = highest = 0

    class SlowEngine(ScriptedEngine):
        async def recognize(self, clip):
            nonlocal active, highest
            active += 1
            highest = max(highest, active)
            await asyncio.sleep(0.01)
            active -= 1

    async def run():
        paced = PacedEngine(SlowEngine([]), 0)
        await asyncio.gather(*(paced.recognize(CLIP) for _ in range(4)))

    asyncio.run(run())
    assert highest == 1


def test_waits_more_each_time_and_continues():
    results, sleeps, notices, requests = recognize([limited(), limited(), SONG])
    assert results == [SONG]
    assert sleeps == notices == [5, 10]
    assert requests == 3


def test_persistent_limit_stops_after_five_minutes():
    [error], sleeps, _, requests = recognize([limited()] * 9)
    assert isinstance(error, EngineRateLimited)
    assert sleeps == [5, 10, 20, 40, 80, 160]
    assert requests == 7


def test_retry_after_is_respected():
    assert recognize([limited(60), SONG])[1] == [60]
    # Nunca se espera menos que lo previsto
    assert recognize([limited(1), SONG])[1] == [5]


def test_a_very_long_wait_fails_at_once():
    [error], sleeps, _, requests = recognize([limited(3600), SONG])
    assert isinstance(error, EngineRateLimited)
    assert (sleeps, requests) == ([], 1)


def test_jitter_makes_waits_longer():
    assert recognize([limited(), SONG], jitter=1)[1] == [6.25]


def test_network_failure_is_repeated():
    results, sleeps, notices, _ = recognize([EngineUnavailable("red"), SONG])
    assert results == [SONG]
    assert sleeps == [2]
    assert notices == []


def test_persistent_failure_stops_after_three_attempts():
    [error], sleeps, _, requests = recognize([EngineUnavailable("red")] * 9)
    assert isinstance(error, EngineUnavailable)
    assert (sleeps, requests) == ([2, 4], 3)


def test_invalid_key_is_not_repeated():
    [error], sleeps, _, requests = recognize([EngineAuthError("clave"), SONG])
    assert isinstance(error, EngineAuthError)
    assert (sleeps, requests) == ([], 1)


def test_attempts_start_again_with_each_clip():
    results, _, _, requests = recognize([limited()] * 4 + [SONG] + [limited()] * 4 + [None], times=2)
    assert results == [SONG, None]
    assert requests == 10


def test_close():
    engine = ScriptedEngine([])
    asyncio.run(PacedEngine(engine, 0).close())
    assert engine.closed


def test_read_retry_after():
    assert read_retry_after(None) is None
    assert read_retry_after("30") == 30
    assert read_retry_after("mañana") is None
    later = datetime.now(UTC) + timedelta(seconds=90)
    assert read_retry_after(format_datetime(later, usegmt=True)) == pytest.approx(90, abs=2)
    assert read_retry_after("Wed, 21 Oct 2015 07:28:00 GMT") == 0
