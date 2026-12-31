"""Listado, búsqueda, filtros, orden y borrado."""

import pytest

from src.core.models import Clip, Match
from src.core.merging import build_entries
from src.core.sampling import Precision
from src.sources.links import Platform
from src.web.store import JobStatus
from tests.web.fakes import make_info


@pytest.fixture
def archive(api):
    """Permite guardar sesiones ya analizadas sin pasar por la cola."""

    def add(external_id, songs=(), finished=True, **changes):
        def save():
            store = api.services.store
            set_id = store.add_set(make_info(external_id, **{"duration": 300, **changes})).id
            job = store.add_job(set_id, "shazam", Precision.NORMAL)
            clips = [Clip(60 * index, Match(artist, title)) for index, (artist, title) in enumerate(songs)]
            if finished:
                store.complete_job(job.id, build_entries(clips, 300))
                return set_id
            store.set_clips_total(job.id, 10)
            for clip in clips:
                store.save_clip(job.id, clip)
            if clips:
                store.save_progress(job.id, build_entries(clips, 300))
            store.stop_job(job.id, JobStatus.FAILED, "x", "Motivo")
            return set_id
        return api.in_loop(save)

    api.add = add
    api.find = lambda **params: api.client.get("/api/sets", params=params).json()
    api.titles = lambda **params: [item["title"] for item in api.find(**params)["items"]]
    return api


def test_empty(archive):
    assert archive.find() == {"items": [], "total": 0, "page": 1, "page_size": 25}


def test_pages(archive):
    for index in range(60):
        archive.add(str(index))
    first, last = archive.find(), archive.find(page=3)
    assert (len(first["items"]), first["total"], len(last["items"])) == (25, 60, 10)
    assert first["items"][0]["title"] == "Sesión 59"
    ids = [item["id"] for page in (1, 2, 3) for item in archive.find(page=page)["items"]]
    assert len(set(ids)) == 60
    assert archive.find(page=4)["items"] == []


def test_item(archive):
    # Dos canciones al principio y después nada hasta el final: 300 - 72 segundos sin identificar
    archive.add("1", [("Angerfist", "Uno"), ("Miss K8", "Dos")])
    item = archive.find()["items"][0]
    assert (item["track_count"], item["identified_percent"], item["status"]) == (2, 24, "completed")
    assert (item["analyzed_percent"], item["error_message"]) == (100, None)
    assert item["matches"] == []


def test_unfinished_sets_are_listed(archive):
    archive.add("1", finished=False)
    item = archive.find()["items"][0]
    assert (item["status"], item["error_message"]) == ("failed", "Motivo")
    assert (item["track_count"], item["identified_percent"], item["analyzed_percent"]) == (0, None, None)


def test_unfinished_sets_show_their_result(archive):
    archive.add("1", [("Angerfist", "Uno"), ("Miss K8", "Dos")], finished=False)
    [item] = archive.find(q="miss k8")["items"]
    assert (item["status"], item["error_message"], item["matches"][0]["title"]) == ("failed", "Motivo", "Dos")
    assert (item["track_count"], item["identified_percent"], item["analyzed_percent"]) == (2, 24, 20)


def test_search_by_song(archive):
    archive.add("1", [("Angerfist", "Uno"), ("Miss K8", "Dos")], title="Festival")
    archive.add("2", [("Otro", "Tres")], title="Angerfist en directo")
    archive.add("3", [("Otro", "Cuatro")], title="Nada que ver")
    found = {item["title"]: item["matches"] for item in archive.find(q="ANGERFIST")["items"]}
    assert set(found) == {"Festival", "Angerfist en directo"}
    assert [(match["artist"], match["position"]) for match in found["Festival"]] == [("Angerfist", 0)]
    assert found["Angerfist en directo"] == []


@pytest.mark.parametrize("text", ["cancion magica", "Mágica CANCIÓN", "magi canci", "canción, mágica!"])
def test_search_ignores_accents_order_and_symbols(archive, text):
    archive.add("1", [("Alguien", "Canción Mágica")])
    archive.add("2", [("Alguien", "Canción")])
    assert archive.titles(q=text) == ["Sesión 1"]


def test_search_joins_set_and_song(archive):
    archive.add("1", [("Angerfist", "Uno"), ("Miss K8", "Dos")], title="Thunderdome")
    archive.add("2", [("Angerfist", "Uno")], title="Defqon")
    items = archive.find(q="thunderdome angerfist")["items"]
    assert [(item["title"], [match["artist"] for match in item["matches"]]) for item in items] == [
        ("Thunderdome", ["Angerfist"])]


def test_words_of_two_songs_do_not_match(archive):
    archive.add("1", [("Angerfist", "Uno"), ("Miss K8", "Dos")])
    assert archive.titles(q="angerfist dos") == []


def test_search_uses_the_corrected_text(archive):
    set_id = archive.add("1", [("Angerfist", "Uno")])
    entry = archive.client.get(f"/api/sets/{set_id}").json()["entries"][0]
    archive.client.patch(f"/api/entries/{entry['id']}", json={"title": "Corregido"})
    assert archive.titles(q="corregido") == ["Sesión 1"]
    assert archive.titles(q="uno") == []
    archive.client.delete(f"/api/entries/{entry['id']}")
    assert archive.titles(q="corregido") == []


def test_special_characters_are_text(archive):
    archive.add("1", title="Al 100% de energía")
    archive.add("2", title="Mil 1000 cosas")
    archive.add("3", title="Drop the bass")
    assert archive.titles(q="100% energia") == ["Al 100% de energía"]
    assert archive.titles(q='"; DROP') == ["Drop the bass"]
    for only_symbols in ("%", "_", "'", '"'):
        assert archive.titles(q=only_symbols) == []
    assert archive.find(q="  ")["total"] == 3


def test_filters_combine_with_the_search(archive):
    archive.add("1", title="Fiesta 2019", platform=Platform.MIXCLOUD)
    archive.add("2", title="Fiesta 2019 bis")
    archive.add("3", title="Fiesta 2020", platform=Platform.MIXCLOUD)
    archive.add("4", title="Rota 2019", platform=Platform.MIXCLOUD, finished=False)
    assert archive.titles(q="2019", platform="mixcloud", status="completed") == ["Fiesta 2019"]
    assert archive.titles(status="failed") == ["Rota 2019"]


def test_sorting(archive):
    archive.add("1", title="Ángel", duration=200)
    archive.add("2", title="zeta", duration=300)
    archive.add("3", title="Beta", duration=100)
    assert archive.titles() == ["Beta", "zeta", "Ángel"]
    assert archive.titles(sort="date", order="asc")[0] in ("Ángel", "Beta", "zeta")
    assert archive.titles(sort="title", order="asc") == ["Ángel", "Beta", "zeta"]
    assert archive.titles(sort="duration", order="desc") == ["zeta", "Ángel", "Beta"]


@pytest.mark.parametrize("params", [{"page": 0}, {"sort": "id; DROP TABLE sets"}, {"platform": "x"}, {"order": "x"}])
def test_invalid_parameters(archive, params):
    response = archive.client.get("/api/sets", params=params)
    assert (response.status_code, response.json()["code"]) == (422, "invalid_request")


def test_delete(archive):
    kept = archive.add("aaaaaaaaaaa", [("Otro", "Uno")])
    removed = archive.analyzed_set("bbbbbbbbbbb")
    assert archive.client.delete(f"/api/sets/{removed['id']}").status_code == 204
    assert archive.client.get(f"/api/sets/{removed['id']}").status_code == 404
    assert archive.client.delete(f"/api/sets/{removed['id']}").status_code == 404
    database = archive.services.archive._database
    for table in ("jobs", "entries"):
        rows = archive.in_loop(database.query, f"SELECT DISTINCT set_id FROM {table}")
        assert [row["set_id"] for row in rows] == [kept]
    assert archive.in_loop(database.query, "SELECT * FROM clips") == []
    again = archive.client.post("/api/sets", json={"url": archive.publish("bbbbbbbbbbb")})
    assert again.status_code == 202


def test_delete_while_analyzing(api):
    api.engine.pause_at = 0
    created = api.client.post("/api/sets", json={"url": api.publish()}).json()
    response = api.client.delete(f"/api/sets/{created['id']}")
    assert (response.status_code, response.json()["code"]) == (409, "set_busy")
    api.client.post(f"/api/jobs/{created['job']['id']}/cancel")
    assert api.client.delete(f"/api/sets/{created['id']}").status_code == 204
