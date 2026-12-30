import asyncio
import json
import os
import sys
import time
from pathlib import Path

import pytest

from src.sources import process
from src.sources.downloader import Downloader, SetInfo, check_duration, translate_error
from src.sources.errors import SourceError
from src.sources.links import Platform, SetLink

FAKE = Path(__file__).with_name("fake_yt_dlp.py")
LINK = SetLink(Platform.SOUNDCLOUD, "https://soundcloud.com/canal/sesion")


def make_info(**changes):
    values = dict(platform=Platform.SOUNDCLOUD, external_id="123", url=LINK.url, title="Sesión", channel="Canal",
                  duration=3600.0)
    return SetInfo(**{**values, **changes})


@pytest.fixture
def record(tmp_path):
    return tmp_path / "record.json"


@pytest.fixture
def downloader(tmp_path, record):
    def create(mode, **options):
        return Downloader(tmp_path, command=(sys.executable, str(FAKE), mode, str(record)), **options)
    return create


def is_alive(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except FileNotFoundError:
        return False


# --- Metadatos ----------------------------------------------------------------------

def test_fetch_info(downloader):
    info = asyncio.run(downloader("info").fetch_info(LINK))
    assert info == make_info(duration=3600.5, thumbnail_url="https://i/1.jpg", audio_bytes=1000,
                             description="A - B")


def test_the_link_cannot_be_read_as_an_option(downloader, record):
    asyncio.run(downloader("info").fetch_info(LINK))
    arguments = json.loads(record.read_text())["arguments"]
    assert arguments[-2:] == ["--", LINK.url]
    assert arguments[arguments.index("--use-extractors") + 1] == "youtube,soundcloud,mixcloud"
    assert not any("cookies" in argument for argument in arguments)


def test_the_token_does_not_reach_the_program(downloader, record, monkeypatch):
    monkeypatch.setenv("TLM_AUDD_API_TOKEN", "clave-secreta")
    asyncio.run(downloader("info").fetch_info(LINK))
    assert "clave-secreta" not in record.read_text()


@pytest.mark.parametrize("mode, code", [("live", "live"), ("garbage", "downloader_outdated"), ("error", "private")])
def test_fetch_info_errors(downloader, mode, code):
    with pytest.raises(SourceError) as error:
        asyncio.run(downloader(mode).fetch_info(LINK))
    assert error.value.code == code


def test_fetch_info_timeout_stops_the_program(downloader, record):
    with pytest.raises(SourceError) as error:
        asyncio.run(downloader("hang", info_timeout=0.5).fetch_info(LINK))
    assert error.value.code == "unreachable"
    assert not any(is_alive(pid) for pid in json.loads(record.read_text()))


# Salidas reales de yt-dlp 2026.12.12, salvo las marcadas, que usan textos de su código o de YouTube
@pytest.mark.parametrize("output, code", [
    ("ERROR: [youtube] aaaaaaaaaaa: This video is unavailable", "not_found"),
    ("ERROR: [soundcloud] ra/x: Unable to download JSON metadata: HTTP Error 404: Not Found (caused by "
     "<HTTPError 404: Not Found>)", "not_found"),
    ("ERROR: [mixcloud] Track not found", "not_found"),
    # Textos del código de yt-dlp
    ("ERROR: [mixcloud] Track unavailable in your country due to licensing restrictions", "geo_restricted"),
    ("ERROR: [mixcloud] Track is restricted", "paid"),
    ("ERROR: [mixcloud] a: This video is only available for registered users", "login_required"),
    ("ERROR: [soundcloud] 1: This video is not available from your location due to geo restriction", "geo_restricted"),
    ("ERROR: [soundcloud] 1: This video is DRM protected", "paid"),
    ("ERROR: Unable to extract client id; please report this issue on  https://github.com/yt-dlp/yt-dlp/issues?q= ",
     "downloader_outdated"),
    # Textos de YouTube
    ("ERROR: [youtube] a: Sign in to confirm you’re not a bot", "platform_blocked"),
    ("ERROR: [youtube] a: Sign in to confirm your age. This video may be inappropriate for some users.",
     "age_restricted"),
    ("ERROR: [youtube] a: Private video. Sign in if you've been granted access to this video", "private"),
    ("ERROR: [youtube] a: This live event will begin in 3 hours.", "live"),
    ("ERROR: [youtube] a: Join this channel to get access to members-only content", "login_required"),
    # Otros
    ("ERROR: unable to write data: [Errno 28] No space left on device", "no_space"),
    ("ERROR: unable to download video data: HTTP Error 403: Forbidden", "downloader_outdated"),
    ("ERROR: [youtube] a: Unable to download webpage: The read operation timed out", "unreachable"),
    ("ERROR: algo nuevo", "platform_error"),
    ("", "platform_error"),
])
def test_translate_error(output, code):
    assert translate_error(output).code == code


def test_warnings_are_not_the_cause():
    output = "WARNING: [soundcloud] only available for registered users\nERROR: [soundcloud] HTTP Error 404: Not Found"
    assert translate_error(output).code == "not_found"


# --- Duración ------------------------------------------------------------------------

def test_check_duration():
    check_duration(make_info(duration=6 * 3600), max_hours=6)
    check_duration(make_info(duration=12), max_hours=6)
    with pytest.raises(SourceError, match="dura 7 h y el máximo es 6 h"):
        check_duration(make_info(duration=7 * 3600), max_hours=6)
    with pytest.raises(SourceError, match="dura 2 h 40 min y el máximo es 2 h 30 min"):
        check_duration(make_info(duration=9600), max_hours=2.5)
    with pytest.raises(SourceError) as error:
        check_duration(make_info(duration=11.9), max_hours=6)
    assert error.value.code == "too_short"


# --- Descarga ------------------------------------------------------------------------

@pytest.mark.parametrize("mode, expected", [("download", [0.5, 1]), ("fragments", [0.25, 0.5, 1])])
def test_download(downloader, tmp_path, mode, expected):
    progress = []
    audio = asyncio.run(downloader(mode).download(make_info(), tmp_path / "job", progress.append))
    assert audio.read_bytes() == b"audio"
    assert progress == expected


@pytest.mark.parametrize("mode, code", [("error", "private"), ("no-file", "downloader_outdated")])
def test_download_errors(downloader, tmp_path, mode, code):
    with pytest.raises(SourceError) as error:
        asyncio.run(downloader(mode).download(make_info(), tmp_path / "job", lambda fraction: None))
    assert error.value.code == code


@pytest.mark.parametrize("mode", ["hang", "stubborn"])
def test_cancel_stops_the_program_and_its_children(downloader, tmp_path, record, monkeypatch, mode):
    monkeypatch.setattr(process, "STOP_GRACE_SECONDS", 0.3)

    async def cancel_when_started():
        started = asyncio.Event()
        task = asyncio.create_task(
            downloader(mode).download(make_info(), tmp_path / "job", lambda fraction: started.set()))
        await asyncio.wait_for(started.wait(), 10)
        pids = json.loads(record.read_text())
        assert all(is_alive(pid) for pid in pids)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        return pids

    pids = asyncio.run(cancel_when_started())
    deadline = time.monotonic() + 2
    while any(is_alive(pid) for pid in pids) and time.monotonic() < deadline:
        time.sleep(0.02)
    assert not any(is_alive(pid) for pid in pids)


def test_not_enough_space(downloader, tmp_path, record):
    info = make_info(audio_bytes=100_000_000)
    with pytest.raises(SourceError) as error:
        asyncio.run(downloader("download", free_bytes=lambda path: 300_000_000)
                    .download(info, tmp_path / "job", lambda fraction: None))
    assert error.value.code == "no_space"
    assert not record.exists()   # ni siquiera se ha lanzado la descarga


def test_space_is_estimated_when_the_size_is_unknown(downloader, tmp_path):
    # 10 horas a 192 kbps son 864 MB; hace falta el doble más el margen
    info = make_info(duration=36_000)
    with pytest.raises(SourceError):
        asyncio.run(downloader("download", free_bytes=lambda path: 1_800_000_000)
                    .download(info, tmp_path / "job", lambda fraction: None))
    asyncio.run(downloader("download", free_bytes=lambda path: 2_000_000_000)
                .download(info, tmp_path / "job", lambda fraction: None))
