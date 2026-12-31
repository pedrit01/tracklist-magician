"""Motores, vista previa, creación de sesiones, progreso y cancelación."""

import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from src.engines.base import EngineRateLimited
from src.sources.errors import SourceError
from src.web.engine_catalog import EngineCatalog
from src.web.errors import ApiError
from src.web.settings import Settings
from tests.web.fakes import song

SECRET = "clave-secreta"


def test_engines(api):
    body = api.client.get("/api/engines").json()
    shazam, audd = body["engines"]
    assert (body["default_engine"], body["default_precision"]) == ("shazam", "normal")
    assert shazam["unavailable_reason"] is None and not shazam["is_paid"]
    # No se pide una clave que esta versión no puede usar
    assert audd["is_paid"] and "todavía no incluye AudD" in audd["unavailable_reason"]
    assert [(item["name"], item["interval_seconds"]) for item in body["precisions"]] == [
        ("fast", 60), ("normal", 30), ("thorough", 15)]


def test_audd_asks_for_its_key():
    audd = EngineCatalog(Settings(audd_api_token=None), {"shazam", "audd"}).offers[1]
    assert "TLM_AUDD_API_TOKEN" in audd.unavailable_reason
    assert EngineCatalog(Settings(audd_api_token=SECRET), {"shazam", "audd"}).offers[1].unavailable_reason is None


def test_the_audd_key_never_leaves(start_api):
    api = start_api(audd_api_token=SECRET)
    answers = [api.client.get("/api/engines"),
               api.client.post("/api/sets", json={"url": api.publish(), "engine": "audd"})]
    assert answers[1].status_code == 422
    assert all(SECRET not in answer.text for answer in answers)


def test_preview(api):
    url = api.publish(title="Mi sesión", duration=3600, thumbnail_url="https://img/1.jpg")
    response = api.client.post("/api/preview", json={"url": url.replace("www.youtube.com/watch?v=", "youtu.be/")})
    body = response.json()
    assert response.status_code == 200
    assert (body["title"], body["duration"], body["platform"]) == ("Mi sesión", 3600, "youtube")
    assert body["existing_set_id"] is None
    assert api.source.downloads == []
    assert api.client.get("/api/sets").json()["total"] == 0


def test_preview_estimates_the_cost(api):
    body = api.client.post("/api/preview", json={"url": api.publish(duration=3600)}).json()
    estimates = {(item["engine"], item["precision"]): item for item in body["estimates"]}
    assert len(estimates) == 6
    assert estimates["audd", "normal"] == {"engine": "audd", "precision": "normal", "requests": 120,
                                           "max_requests": 240, "cost": 0.6, "max_cost": 1.2, "over_limit": False}
    # Shazam puede probar cada fragmento a tres velocidades
    shazam = estimates["shazam", "normal"]
    assert (shazam["requests"], shazam["max_requests"], shazam["cost"]) == (120, 480, None)


@pytest.mark.parametrize("url, code", [
    ("https://ejemplo.com/sesion.mp3", "unsupported_link"),
    ("http://192.168.1.1/", "unsupported_link"),
    ("https://soundcloud.com/canal", "not_a_set"),
    ("", "unsupported_link"),
])
@pytest.mark.parametrize("path", ["/api/preview", "/api/sets"])
def test_rejected_links(api, path, url, code):
    response = api.client.post(path, json={"url": url})
    assert (response.status_code, response.json()["code"]) == (422, code)


@pytest.mark.parametrize("path", ["/api/preview", "/api/sets"])
def test_too_long(start_api, path):
    api = start_api(max_duration_hours=6)
    response = api.client.post(path, json={"url": api.publish(duration=7 * 3600)})
    assert response.status_code == 422
    assert "7 h" in response.json()["message"] and "6 h" in response.json()["message"]


@pytest.mark.parametrize("code, status", [("private", 422), ("unreachable", 502), ("downloader_outdated", 502)])
def test_platform_errors(api, code, status):
    api.source.error = SourceError(code, "Motivo")
    response = api.client.post("/api/preview", json={"url": api.publish()})
    assert (response.status_code, response.json()) == (status, {"code": code, "message": "Motivo"})


def test_create_set(api):
    response = api.client.post("/api/sets", json={"url": api.publish()})
    body = response.json()
    assert response.status_code == 202
    assert (body["job"]["engine"], body["job"]["precision"]) == ("shazam", "normal")
    assert body["analysis"] is None and body["identified_percent"] is None
    assert api.wait(body["job"]["id"]).status == "completed"


def test_same_set_with_another_link(api):
    first = api.analyzed_set("bbbbbbbbbbb")
    response = api.client.post("/api/sets", json={"url": "https://youtu.be/bbbbbbbbbbb?t=120"})
    assert (response.status_code, response.json()["id"]) == (200, first["id"])
    assert response.json()["job"]["id"] == first["job"]["id"]
    preview = api.client.post("/api/preview", json={"url": "https://youtu.be/bbbbbbbbbbb"})
    assert preview.json()["existing_set_id"] == first["id"]


def test_set_already_being_analyzed(api):
    api.engine.pause_at = 0
    url = api.publish()
    first = api.client.post("/api/sets", json={"url": url})
    second = api.client.post("/api/sets", json={"url": url})
    assert (first.status_code, second.status_code) == (202, 200)
    assert second.json()["job"]["id"] == first.json()["job"]["id"]


@pytest.mark.parametrize("changes, code", [
    ({"engine": "audd"}, "engine_not_available"), ({"engine": "otro"}, "unknown_engine"),
    ({"precision": "otra"}, "invalid_request")])
def test_invalid_options_save_nothing(api, changes, code):
    response = api.client.post("/api/sets", json={"url": api.publish(), **changes})
    assert (response.status_code, response.json()["code"]) == (422, code)
    assert api.client.get("/api/sets").json()["total"] == 0


def test_request_limit():
    settings = Settings(audd_api_token=SECRET, audd_max_requests=240)
    catalog = EngineCatalog(settings, {"shazam", "audd"})
    catalog.check("audd", "normal", 3600)              # 240 como máximo: justo en el tope
    catalog.check("shazam", "thorough", 6 * 3600)      # sin tope
    with pytest.raises(ApiError) as caught:
        catalog.check("audd", "thorough", 3600)
    assert (caught.value.status, caught.value.code) == (422, "too_many_requests")
    assert "480" in caught.value.message and "240" in caught.value.message


def test_queue_positions_and_cancel(api):
    api.engine.pause_at = 0
    jobs = [api.client.post("/api/sets", json={"url": api.publish(name * 11)}).json()["job"]["id"] for name in "abc"]
    api.wait_until_paused()
    sets = api.client.get("/api/sets", params={"order": "asc"}).json()["items"]
    details = [api.client.get(f"/api/sets/{item['id']}").json()["job"] for item in sorted(sets, key=lambda i: i["id"])]
    assert [job["queue_position"] for job in details] == [None, 1, 2]

    cancelled = api.client.post(f"/api/jobs/{jobs[1]}/cancel")
    assert (cancelled.status_code, cancelled.json()["status"]) == (200, "cancelled")
    again = api.client.post(f"/api/jobs/{jobs[1]}/cancel")
    assert (again.status_code, again.json()["code"]) == (409, "job_finished")
    assert api.client.post("/api/jobs/999/cancel").status_code == 404


def _events(response):
    return [json.loads(line.removeprefix("data: ")) for line in response.text.splitlines() if line.startswith("data: ")]


def test_events_for_a_late_client(api):
    api.engine.pause_at = 3
    job_id = api.client.post("/api/sets", json={"url": api.publish()}).json()["job"]["id"]
    api.wait_until_paused()
    with ThreadPoolExecutor() as pool:
        reading = pool.submit(api.client.get, f"/api/jobs/{job_id}/events")
        _wait_for_follower(api)
        api.resume()
        response = reading.result(timeout=10)
    events = _events(response)
    assert response.headers["content-type"].startswith("text/event-stream")
    assert (events[0]["status"], events[0]["clips_done"], events[0]["clips_total"]) == ("recognizing", 3, 10)
    assert events[0]["waiting"] and events[0]["tracks_found"] == 1
    assert (events[-1]["status"], events[-1]["clips_done"]) == ("completed", 10)


def _wait_for_follower(api):
    """Espera a que el flujo haya enviado el primer estado y esté pendiente de cambios."""
    async def poll():
        import asyncio
        async with asyncio.timeout(5):
            while not api.services.jobs._changed._waiters:
                await asyncio.sleep(0.01)
    api.client.portal.call(poll)


def test_events_of_a_finished_job(api):
    job_id = api.analyzed_set()["job"]["id"]
    events = _events(api.client.get(f"/api/jobs/{job_id}/events"))
    assert [event["status"] for event in events] == ["completed"]


def test_events_of_an_unknown_job(api):
    response = api.client.get("/api/jobs/999/events")
    assert (response.status_code, response.json()["code"]) == (404, "not_found")


def test_retry_continues_the_failed_job(api):
    def fail_at_five(index):
        if index == 5:
            raise EngineRateLimited("Demasiadas")
        return song("A")
    api.engine.answer = fail_at_five
    failed = api.analyzed_set()
    assert (failed["job"]["status"], failed["job"]["error_code"]) == ("failed", "engine_limited")
    assert (failed["analysis"]["is_complete"], failed["analysis"]["percent"]) == (False, 50)
    assert failed["analysis"]["job_id"] == failed["job"]["id"] and failed["analysis"]["finished_at"]
    assert [(entry["title"], entry["analyzed"]) for entry in failed["entries"]] == [("A", True), ("", False)]
    assert (failed["track_count"], failed["identified_percent"]) == (1, 50)

    api.engine.answer = lambda index: song("A")
    response = api.client.post(f"/api/sets/{failed['id']}/jobs", json={})
    assert (response.status_code, response.json()["id"]) == (202, failed["job"]["id"])
    assert api.wait(failed["job"]["id"]).status == "completed"
    assert api.engine.requests == 6 + 5
    analysis = api.client.get(f"/api/sets/{failed['id']}").json()["analysis"]
    assert (analysis["is_complete"], analysis["percent"]) == (True, 100)


def test_analyze_again_with_another_precision(api):
    first = api.analyzed_set()
    response = api.client.post(f"/api/sets/{first['id']}/jobs", json={"precision": "fast"})
    assert response.status_code == 202
    api.wait(response.json()["id"])
    second = api.client.get(f"/api/sets/{first['id']}").json()
    assert second["analysis"]["precision"] == "fast"
    assert second["job"]["id"] != first["job"]["id"]


def test_analyze_again_asks_before_losing_edits(api):
    first = api.analyzed_set()
    api.client.patch(f"/api/entries/{first['entries'][0]['id']}", json={"title": "Otra"})
    url = f"/api/sets/{first['id']}/jobs"
    refused = api.client.post(url, json={})
    assert (refused.status_code, refused.json()["code"]) == (409, "edits_would_be_lost")
    assert api.client.post(url, json={"discard_edits": True}).status_code == 202


def test_analyze_again_checks_the_engine(api):
    first = api.analyzed_set()
    assert api.client.post(f"/api/sets/{first['id']}/jobs", json={"engine": "audd"}).status_code == 422
    assert api.client.post("/api/sets/999/jobs", json={}).status_code == 404
