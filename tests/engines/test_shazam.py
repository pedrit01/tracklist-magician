import asyncio
import json
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

from src.core.models import Match
from src.engines.base import EngineUnavailable
from src.engines.shazam import ShazamEngine, read_answer
from src.sources.audio import extract_clip

ANSWERS = Path(__file__).with_name("answers")


@pytest.fixture
def answer():
    return json.loads((ANSWERS / "shazam_match.json").read_text())


def test_read_answer(answer):
    assert read_answer(answer) == Match(
        artist="Fred again..",
        title="Tanya (Maybe Life)",
        track_id="591262572",
        label="Atlantic Records UK",
        isrc="GBAHS2101343",
        artwork_url=answer["track"]["images"]["coverart"],
        link="https://www.shazam.com/track/591262572/tanya-maybe-life",
    )


def test_optional_data_can_be_missing(answer):
    for name in ("sections", "isrc", "images", "url"):
        del answer["track"][name]
    match = read_answer(answer)
    assert (match.label, match.isrc, match.artwork_url, match.link) == (None, None, None, None)
    assert match.title == "Tanya (Maybe Life)"


def test_damaged_clip(tmp_path):
    clip = tmp_path / "clip.wav"
    clip.write_bytes(b"esto no es audio")
    with pytest.raises(EngineUnavailable, match="fragmento"):
        asyncio.run(ShazamEngine().recognize(clip))


@pytest.mark.live
def test_real_song(tmp_path):
    """Reconoce el avance público de una canción conocida."""
    query = urllib.parse.urlencode({"term": "Gloria Gaynor I Will Survive", "entity": "song", "limit": 1})
    with urllib.request.urlopen(f"https://itunes.apple.com/search?{query}", timeout=20) as response:
        preview = json.load(response)["results"][0]["previewUrl"]
    audio = tmp_path / "audio.m4a"
    with urllib.request.urlopen(preview, timeout=20) as response:
        audio.write_bytes(response.read())

    async def recognize():
        await extract_clip(audio, 5, tmp_path / "clip.wav")
        engine = ShazamEngine()
        try:
            return await engine.recognize(tmp_path / "clip.wav")
        finally:
            await engine.close()

    match = asyncio.run(recognize())
    assert match is not None
    assert "Gloria Gaynor" in match.artist
    assert "Survive" in match.title
