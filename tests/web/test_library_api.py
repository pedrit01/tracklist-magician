"""Rutas de la biblioteca, y las canciones que se reconocen con ella."""

import time

import pytest

SYLVER = "Cantaos/Sylver/07.Sylver - Forgiven.flac"


@pytest.fixture
def with_music(start_api, tmp_path, fast_files):
    """La aplicación con una carpeta de música configurada."""
    api = start_api(music_dir="/Disco/Musica")
    api.music = tmp_path / "host" / "Disco" / "Musica"
    api.music.mkdir(parents=True)
    api.library = lambda: api.client.get("/api/library").json()

    def updated():
        deadline = time.monotonic() + 10
        while api.library()["update"]:
            assert time.monotonic() < deadline
            time.sleep(0.01)
        return api.library()

    api.updated = updated
    return api


@pytest.fixture
def owned(with_music):
    """Una sesión en la que suena una canción de la biblioteca y después otra que solo conoce el motor."""
    api = with_music
    api.own(SYLVER, "Milk Inc.", "Promise (DJ Philip Mix)")      # con las etiquetas de otra canción
    api.index.sounds = {(position, 1.0): [("07.Sylver - Forgiven.flac", 0.4, position)] for position in (0, 60, 120)}
    api.detail = api.analyzed_set()
    api.entry = api.detail["entries"][0]
    return api


def test_not_configured(api):
    assert api.client.get("/api/library").json() == {
        "folder": None, "is_available": False, "songs": 0, "pending": 0, "skipped": 0, "unreadable": 0,
        "updated_at": None, "update": None, "problem": None}
    response = api.client.post("/api/library/update")
    assert response.status_code == 409
    assert response.json()["code"] == "library_not_configured"
    assert "TLM_MUSIC_DIR" in response.json()["message"]


def test_update(with_music):
    (with_music.music / "a.mp3").write_text("300|A|Uno")
    (with_music.music / "roto.mp3").write_text("no es audio")
    response = with_music.client.post("/api/library/update")
    assert response.status_code == 202
    assert response.json()["update"] == {"files_done": 0, "files_total": None, "seconds_left": None}
    library = with_music.updated()
    assert (library["folder"], library["songs"], library["unreadable"]) == ("/Disco/Musica", 1, 1)
    assert library["updated_at"] and library["problem"] is None
    assert with_music.client.get("/api/library/unreadable").json() == ["roto.mp3"]


def test_disconnected_disk(with_music):
    with_music.music.rmdir()
    assert with_music.client.post("/api/library/update").status_code == 202
    library = with_music.updated()
    assert (library["is_available"], library["problem"]["code"]) == (False, "folder_unavailable")


def test_cancel(with_music):
    (with_music.music / "a.mp3").write_text("300|A|Uno")
    with_music.index.pause_at = "a.mp3"
    with_music.client.post("/api/library/update")
    with_music.client.portal.call(with_music.index.paused.wait)
    again = with_music.client.post("/api/library/update")
    assert (again.status_code, again.json()["code"]) == (409, "library_busy")
    cancelled = with_music.client.post("/api/library/cancel")
    assert cancelled.status_code == 200
    assert (cancelled.json()["update"], cancelled.json()["pending"]) == (None, 1)
    nothing = with_music.client.post("/api/library/cancel")
    assert (nothing.status_code, nothing.json()["code"]) == (409, "library_idle")


def test_songs_say_in_which_file_they_are(owned):
    song, other = owned.detail["entries"]
    assert (song["artist"], song["title"], song["library_path"]) == ("Sylver", "Forgiven", SYLVER)
    assert (song["confidence"], song["detections"], song["edited"]) == ("sure", 5, False)
    assert other["library_path"] is None
    assert owned.detail["job"]["library_percent"] is None


def test_correcting_the_name_keeps_the_file(owned):
    url = f"/api/entries/{owned.entry['id']}"
    edited = owned.client.patch(url, json={"title": "Otro título", "artist": "Otro"}).json()
    assert (edited["title"], edited["library_path"], edited["can_restore"]) == ("Otro título", SYLVER, True)
    restored = owned.client.post(f"{url}/restore").json()
    assert restored == owned.entry


def test_analyzing_again_searches_again(owned):
    owned.index.sounds = {}
    job = owned.client.post(f"/api/sets/{owned.detail['id']}/jobs", json={}).json()
    owned.wait(job["id"])
    entries = owned.client.get(f"/api/sets/{owned.detail['id']}").json()["entries"]
    assert [entry["library_path"] for entry in entries] == [None]
