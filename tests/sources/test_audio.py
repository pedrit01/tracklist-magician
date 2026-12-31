import asyncio
import subprocess
import wave
from array import array

import pytest

from src.sources.audio import check_complete, extract_clip, has_sound, read_duration
from src.sources.errors import SourceError


@pytest.fixture(scope="module")
def audio(tmp_path_factory):
    """40 segundos en estéreo: silencio hasta el segundo 20 y un tono después."""
    path = tmp_path_factory.mktemp("audio") / "audio.m4a"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=40",
                    "-af", "volume=0:enable='lt(t,20)'", "-ac", "2", str(path)], check=True)
    return path


def test_read_duration(audio):
    assert asyncio.run(read_duration(audio)) == pytest.approx(40, abs=0.1)


@pytest.mark.parametrize("position", [0, 14, 28])
def test_clip_format(audio, tmp_path, position):
    target = tmp_path / "clip.wav"
    asyncio.run(extract_clip(audio, position, target))
    with wave.open(str(target)) as clip:
        assert (clip.getnchannels(), clip.getsampwidth(), clip.getframerate()) == (1, 2, 44100)
        assert clip.getnframes() / 44100 == pytest.approx(12, abs=0.05)


def test_clip_starts_at_its_position(audio, tmp_path):
    target = tmp_path / "clip.wav"
    asyncio.run(extract_clip(audio, 14, target))
    with wave.open(str(target)) as clip:
        samples = array("h", clip.readframes(clip.getnframes()))
    first_sound = next(index for index, sample in enumerate(samples) if abs(sample) > 1000)
    assert first_sound / 44100 == pytest.approx(6, abs=0.1)


@pytest.mark.parametrize("position, expected", [(0, False), (14, False), (16, True), (28, True)])
def test_clips_with_too_much_silence(audio, tmp_path, position, expected):
    target = tmp_path / "clip.wav"
    asyncio.run(extract_clip(audio, position, target))
    assert has_sound(target) is expected


def test_damaged_file(tmp_path):
    broken = tmp_path / "audio.m4a"
    broken.write_bytes(b"esto no es audio")
    for action in (read_duration(broken), extract_clip(broken, 0, tmp_path / "clip.wav")):
        with pytest.raises(SourceError) as error:
            asyncio.run(action)
        assert error.value.code == "unreadable_audio"


def test_check_complete():
    check_complete(5400, announced=5400)
    check_complete(5130, announced=5400)
    with pytest.raises(SourceError) as error:
        check_complete(30, announced=5400)
    assert error.value.code == "incomplete_audio"


@pytest.mark.parametrize("speed", [0.94, 0.88])
def test_slower_clip(audio, tmp_path, speed):
    target = tmp_path / "clip.wav"
    asyncio.run(extract_clip(audio, 14, target, speed))
    with wave.open(str(target)) as clip:
        assert clip.getframerate() == 44100
        samples = array("h", clip.readframes(clip.getnframes()))
    assert len(samples) / 44100 == pytest.approx(12, abs=0.05)
    # El tono empieza 6 segundos después del corte, que ralentizados son más
    first_sound = next(index for index, sample in enumerate(samples) if abs(sample) > 1000)
    assert first_sound / 44100 == pytest.approx(6 / speed, abs=0.1)
    second = samples[-2 * 44100:-44100]
    cycles = sum(before < 0 <= after for before, after in zip(second, second[1:]))
    assert cycles == pytest.approx(440 * speed, abs=2)
