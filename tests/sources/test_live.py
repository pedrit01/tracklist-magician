"""Consultas reales a cada plataforma: pytest -m live"""

import asyncio

import pytest

from src.sources.downloader import Downloader
from src.sources.links import resolve_link

pytestmark = pytest.mark.live


@pytest.mark.parametrize("url, channel, duration", [
    ("https://youtu.be/T1tcUfUhR5U", "Boiler Room", 3595),
    ("https://soundcloud.com/sandrien/sandrien-resident-advisor-podcast-ra416", "Sandrien", 5280),
    ("https://www.mixcloud.com/spartacus/party-time/", "Spartacus", 3361),
])
def test_public_set(tmp_path, url, channel, duration):
    async def fetch():
        return await Downloader(tmp_path).fetch_info(await resolve_link(url))

    info = asyncio.run(fetch())
    assert info.channel == channel
    assert info.duration == pytest.approx(duration, abs=2)
    assert info.title and info.external_id and info.thumbnail_url
