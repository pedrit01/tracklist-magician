"""Tracklist y sus correcciones. La sesión dura 5 minutos: suena A (4 fragmentos),
no se reconoce nada (4 y los de la segunda pasada) y acaba con B, una sola vez."""

import pytest

from src.core.models import Match
from src.sources.links import Platform

A = Match(artist="Bossma 7", title="Heroes (DJ Juanma Remix)", track_id="a", label="Sello", isrc="ES1",
          artwork_url="https://img/a.jpg", link="https://shazam/a")
B = Match(artist="Otro", title="Final", track_id="b", isrc="ES2")
LAST = 270


@pytest.fixture
def tracklist(api):
    api.engine.answer = lambda index: A if index < 4 else B if index == 9 else None
    detail = api.analyzed_set()
    api.set_id = detail["id"]
    api.detail = lambda: api.client.get(f"/api/sets/{api.set_id}").json()
    api.a, api.gap, api.b = detail["entries"]
    api.patch = lambda entry, **changes: api.client.patch(f"/api/entries/{entry['id']}", json=changes)
    api.restore = lambda entry: api.client.post(f"/api/entries/{entry['id']}/restore")
    api.remove = lambda entry: api.client.delete(f"/api/entries/{entry['id']}")
    return api


def test_content(tracklist):
    a, gap, b = tracklist.a, tracklist.gap, tracklist.b
    assert (a["artist"], a["title"], a["version"]) == ("Bossma 7", "Heroes", "DJ Juanma Remix")
    assert (a["position"], a["confidence"], a["detections"], a["isrc"]) == (0, "sure", 4, "ES1")
    assert (gap["kind"], gap["position"], gap["end_position"], gap["confidence"]) == ("unidentified", 102, LAST, None)
    assert (b["position"], b["confidence"], b["label"]) == (LAST, "doubtful", None)
    assert not any(entry["edited"] or entry["can_restore"] for entry in (a, gap, b))


def test_summary(tracklist):
    detail = tracklist.detail()
    assert (detail["track_count"], detail["identified_percent"]) == (2, 44)     # 168 de 300 s sin identificar
    assert detail["analysis"]["engine"] == "shazam" and detail["analysis"]["finished_at"]
    assert not detail["has_edits"]


def test_unknown_set(api):
    assert api.client.get("/api/sets/999").json() == {"code": "not_found", "message": "No existe esa sesión"}


@pytest.mark.parametrize("platform, url, expected", [
    (Platform.YOUTUBE, "https://www.youtube.com/watch?v=x", "https://www.youtube.com/watch?v=x&t=3750s"),
    (Platform.SOUNDCLOUD, "https://soundcloud.com/a/b", "https://soundcloud.com/a/b#t=1:02:30"),
    (Platform.MIXCLOUD, "https://www.mixcloud.com/a/b/", "https://www.mixcloud.com/a/b/"),
])
def test_link_to_the_minute(platform, url, expected):
    from src.sources.links import link_at
    assert link_at(platform, url, 3750) == expected


def test_entries_link_to_their_minute(tracklist):
    assert tracklist.b["set_url"].endswith("&t=270s")


def test_edit(tracklist):
    body = tracklist.patch(tracklist.a, title="  Otro   título ").json()
    assert (body["title"], body["artist"], body["edited"], body["can_restore"]) == ("Otro título", "Bossma 7", True, True)
    assert tracklist.detail()["entries"][0]["title"] == "Otro título"
    assert tracklist.detail()["has_edits"]


def test_another_song_loses_the_data_of_the_first(tracklist):
    typo = tracklist.patch(tracklist.a, artist="BOSSMA-7").json()
    assert typo["isrc"] == "ES1"
    other = tracklist.patch(tracklist.a, version="").json()
    assert [other[name] for name in ("label", "isrc", "artwork_url", "link")] == [None] * 4


def test_moving_sorts_the_list(tracklist):
    tracklist.patch(tracklist.b, position=50)
    entries = tracklist.detail()["entries"]
    assert [entry["title"] for entry in entries] == ["Heroes", "Final", ""]
    assert entries[1]["isrc"] == "ES2"


def test_moving_past_the_end_keeps_a_valid_range(tracklist):
    body = tracklist.patch(tracklist.a, position=200).json()
    assert (body["position"], body["end_position"]) == (200, 200)


@pytest.mark.parametrize("changes, word", [
    ({"title": " "}, "título"), ({"position": 301}, "minuto"), ({"position": -1}, "position"),
    ({"title": "x" * 501}, "title"), ({}, "cambio")])
def test_invalid_edits(tracklist, changes, word):
    response = tracklist.patch(tracklist.a, **changes)
    assert response.status_code == 422
    assert word in response.json()["message"]
    assert tracklist.detail()["entries"][0] == tracklist.a


def test_the_same_data_is_not_an_edit(tracklist):
    body = tracklist.patch(tracklist.b, title="Final", position=LAST).json()
    assert body == tracklist.b


def test_confirm(tracklist):
    body = tracklist.patch(tracklist.b, confirmed=True).json()
    assert (body["confidence"], body["confirmed"], body["edited"]) == ("sure", True, False)
    assert body["isrc"] == "ES2"
    # Confirmar una segura no cambia nada
    assert tracklist.patch(tracklist.a, confirmed=True).json() == tracklist.a


def test_editing_a_doubtful_song_makes_it_sure(tracklist):
    assert tracklist.patch(tracklist.b, title="Principio").json()["confidence"] == "sure"


def test_identify_a_gap(tracklist):
    body = tracklist.patch(tracklist.gap, artist="Yo", title="Encontrada").json()
    assert (body["kind"], body["position"], body["edited"]) == ("track", 102, True)
    assert tracklist.detail()["identified_percent"] == 100
    restored = tracklist.restore(tracklist.gap).json()
    assert restored == tracklist.gap


@pytest.mark.parametrize("changes", [{"artist": "Yo"}, {"confirmed": True}, {"position": 5}])
def test_a_gap_needs_a_title(tracklist, changes):
    assert tracklist.patch(tracklist.gap, **changes).status_code == 422
    assert tracklist.detail()["entries"][1] == tracklist.gap


def test_a_gap_cannot_be_removed(tracklist):
    assert tracklist.remove(tracklist.gap).status_code == 422


def test_add(tracklist):
    url = f"/api/sets/{tracklist.set_id}/entries"
    response = tracklist.client.post(url, json={"position": 200, "title": "Nueva", "artist": "Yo"})
    body = response.json()
    assert (response.status_code, body["confidence"], body["edited"], body["can_restore"]) == (201, "sure", True, False)
    assert [entry["title"] for entry in tracklist.detail()["entries"]] == ["Heroes", "", "Nueva", "Final"]
    assert tracklist.restore(body).json()["code"] == "nothing_to_restore"
    for wrong in ({"position": 301, "title": "x"}, {"position": 1, "title": ""}, {"position": 1}, {"title": "x"}):
        assert tracklist.client.post(url, json=wrong).status_code == 422


def test_added_and_removed_leaves_nothing_to_lose(tracklist):
    url = f"/api/sets/{tracklist.set_id}/entries"
    added = tracklist.client.post(url, json={"position": 200, "title": "Nueva"}).json()
    assert tracklist.detail()["has_edits"]
    tracklist.remove(added)
    assert not tracklist.detail()["has_edits"]
    assert tracklist.restore(added).json()["title"] == "Nueva"


def test_restore_an_edit(tracklist):
    tracklist.patch(tracklist.b, artist="X", title="Y", version="Z", position=10)
    assert tracklist.restore(tracklist.b).json() == tracklist.b
    assert not tracklist.detail()["has_edits"]


def test_restore_a_confirmation(tracklist):
    tracklist.patch(tracklist.b, confirmed=True)
    assert tracklist.restore(tracklist.b).json() == tracklist.b


def test_undo_a_removal_keeps_the_edit(tracklist):
    edited = tracklist.patch(tracklist.a, title="Editada").json()
    assert tracklist.remove(tracklist.a).status_code == 204
    assert [entry["id"] for entry in tracklist.detail()["entries"]] == [tracklist.gap["id"], tracklist.b["id"]]
    assert tracklist.patch(tracklist.a, title="X").status_code == 409
    assert tracklist.remove(tracklist.a).status_code == 409
    assert tracklist.restore(tracklist.a).json() == edited


def test_unknown_entry(tracklist):
    nobody = {"id": 999}
    for response in (tracklist.patch(nobody, title="x"), tracklist.remove(nobody), tracklist.restore(nobody)):
        assert (response.status_code, response.json()["code"]) == (404, "not_found")


def test_no_changes_while_analyzing(tracklist):
    tracklist.engine.paused.clear()
    tracklist.engine.pause_at = tracklist.engine.requests
    tracklist.client.post(f"/api/sets/{tracklist.set_id}/jobs", json={})
    tracklist.wait_until_paused()
    add = tracklist.client.post(f"/api/sets/{tracklist.set_id}/entries", json={"position": 1, "title": "x"})
    for response in (add, tracklist.patch(tracklist.a, title="x"), tracklist.remove(tracklist.a),
                     tracklist.restore(tracklist.a)):
        assert (response.status_code, response.json()["code"]) == (409, "set_busy")
    # Mientras tanto se sigue viendo el tracklist anterior
    assert tracklist.detail()["entries"][0] == tracklist.a


def test_no_songs_without_a_tracklist(api):
    api.source.error = None
    api.engine.pause_at = 0
    created = api.client.post("/api/sets", json={"url": api.publish()}).json()
    api.client.post(f"/api/jobs/{created['job']['id']}/cancel")
    response = api.client.post(f"/api/sets/{created['id']}/entries", json={"position": 1, "title": "x"})
    assert (response.status_code, response.json()["code"]) == (409, "no_tracklist")


# --- Tracklist del autor -------------------------------------------------------------------

@pytest.fixture
def published(api):
    """A está en la lista, Falta no se ha reconocido y B no está en la lista."""
    api.engine.answer = lambda index: A if index < 4 else B if index == 9 else None
    return api.analyzed_set(description="0:00 Bossma 7 - Heroes\n2:30 X - Falta (Y Remix)\n4:00 Z - Otra")


def test_relation_with_the_published_tracklist(published):
    assert published["published_count"] == 3
    assert [(entry["title"], entry["position"], entry["list_status"]) for entry in published["entries"]] == [
        ("Heroes", 0, "listed"), ("Falta", 150, "proposed"), ("Otra", 240, "proposed"), ("Final", LAST, "unlisted")]
    proposal = published["entries"][1]
    assert (proposal["version"], proposal["confidence"], proposal["detections"]) == ("Y Remix", "doubtful", 0)


def test_without_a_published_tracklist(tracklist):
    detail = tracklist.detail()
    assert detail["published_count"] == 0
    assert {entry["list_status"] for entry in detail["entries"]} == {None}


def test_editing_a_proposal_forgets_the_list_until_it_is_restored(api, published):
    proposal = published["entries"][1]
    edited = api.client.patch(f"/api/entries/{proposal['id']}", json={"title": "Mía"}).json()
    assert (edited["list_status"], edited["edited"]) == (None, True)
    assert api.client.post(f"/api/entries/{proposal['id']}/restore").json() == proposal


def test_proposals_are_exported_only_with_the_doubtful_songs(api, published):
    export = lambda doubtful: api.client.get(f"/api/sets/{published['id']}/export",
                                             params={"format": "txt", "include_doubtful": doubtful}).text
    assert "02:30 X - Falta (Y Remix)" in export(True)
    assert "Falta" not in export(False)
