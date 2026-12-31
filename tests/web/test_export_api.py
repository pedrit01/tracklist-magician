import csv
import io
from urllib.parse import unquote

import pytest

from src.engines.base import EngineRateLimited
from tests.web.fakes import song


@pytest.fixture
def exported(api):
    """A segura, un tramo sin identificar y B dudosa."""
    api.engine.answer = lambda index: song("A") if index < 4 else song("B") if index == 9 else None
    api.detail = api.analyzed_set(title="Canción / Ñu: 2019?")

    def export(format="csv", **params):
        return api.client.get(f"/api/sets/{api.detail['id']}/export", params={"format": format, **params})

    api.export = export
    api.rows = lambda **params: list(csv.reader(io.StringIO(export(**params).content.decode("utf-8-sig")),
                                                delimiter=";"))[1:]
    return api


@pytest.mark.parametrize("format, media_type", [
    ("csv", "text/csv"), ("txt", "text/plain"),
    ("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")])
def test_download(exported, format, media_type):
    response = exported.export(format)
    kind, name = response.headers["content-disposition"].split("; filename*=UTF-8''")
    assert response.status_code == 200
    assert response.headers["content-type"].split(";")[0] == media_type
    assert (kind, unquote(name)) == ("attachment", f"Canción - Ñu 2019.{format}")
    assert response.content


def test_text(exported):
    assert exported.export("txt").text == "00:00 Artista A - A\n01:42 ID - ID\n04:30 Artista B - B\n"


def test_doubtful_songs_can_be_left_out(exported):
    assert [row[2] for row in exported.rows()] == ["A", "B"]
    assert [row[2] for row in exported.rows(include_doubtful=False)] == ["A"]
    assert "Artista B" not in exported.export("txt", include_doubtful=False).text


def test_corrections_are_exported_as_sure(exported):
    a, _, b = exported.detail["entries"]
    exported.client.patch(f"/api/entries/{a['id']}", json={"title": "Corregida"})
    exported.client.patch(f"/api/entries/{b['id']}", json={"confirmed": True})
    assert [(row[2], row[5]) for row in exported.rows(include_doubtful=False)] == [
        ("Corregida", "Segura"), ("B", "Segura")]


def test_link_and_set_columns(exported):
    assert exported.rows()[1][8] == "Canción / Ñu: 2019?"
    assert exported.rows()[1][9].endswith("&t=270s")


def test_nothing_to_export(exported):
    a, _, b = exported.detail["entries"]
    exported.client.delete(f"/api/entries/{a['id']}")
    assert exported.export("csv", include_doubtful=False).json()["code"] == "nothing_to_export"
    exported.client.delete(f"/api/entries/{b['id']}")
    for format in ("csv", "xlsx", "txt"):
        response = exported.export(format)
        assert (response.status_code, response.json()["code"]) == (409, "nothing_to_export")


def test_stopped_analysis(api):
    def limited(index):
        if index == 4:
            raise EngineRateLimited("Demasiadas")
        return song("A")
    api.engine.answer = limited
    stopped = api.analyzed_set()
    text = api.client.get(f"/api/sets/{stopped['id']}/export", params={"format": "txt"}).text
    assert text == "00:00 Artista A - A\n02:00 ID - ID\n"


def test_unfinished_set(api):
    api.engine.pause_at = 0
    created = api.client.post("/api/sets", json={"url": api.publish()}).json()
    response = api.client.get(f"/api/sets/{created['id']}/export", params={"format": "csv"})
    assert (response.status_code, response.json()["code"]) == (409, "no_tracklist")


def test_invalid_requests(exported):
    assert exported.export("pdf").status_code == 422
    assert exported.client.get("/api/sets/999/export", params={"format": "csv"}).status_code == 404
