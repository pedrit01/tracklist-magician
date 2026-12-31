import pytest


@pytest.mark.parametrize("host", ["localhost", "localhost:8001", "127.0.0.1:8001", "LOCALHOST:8001"])
def test_own_hosts(api, host):
    assert api.client.get("/api/health", headers={"Host": host}).status_code == 200


@pytest.mark.parametrize("host", ["ejemplo.com", "localhost.ejemplo.com", "192.168.1.10:8001", "", "[", "a@b:x"])
def test_other_hosts(api, host):
    response = api.client.get("/api/sets", headers={"Host": host})
    assert (response.status_code, response.json()["code"]) == (403, "forbidden_host")


def test_configured_host(start_api):
    api = start_api(allowed_hosts="mi-mac.local")
    assert api.client.get("/api/health", headers={"Host": "mi-mac.local:8001"}).status_code == 200
    assert api.client.get("/api/health", headers={"Host": "localhost"}).status_code == 403


@pytest.mark.parametrize("origin", ["https://ejemplo.com", "null", "http://localhost:3000", "http://["])
def test_changes_from_another_page(api, origin):
    created = api.analyzed_set()
    headers = {"Host": "localhost:8001", "Origin": origin}
    for method, path in (("DELETE", f"/api/sets/{created['id']}"), ("POST", f"/api/sets/{created['id']}/jobs")):
        response = api.client.request(method, path, headers=headers)
        assert (response.status_code, response.json()["code"]) == (403, "forbidden_origin")
    after = api.client.get(f"/api/sets/{created['id']}").json()
    assert after["job"] == created["job"]


def test_changes_from_the_own_page(api):
    created = api.analyzed_set()
    headers = {"Host": "localhost:8001", "Origin": "http://localhost:8001"}
    assert api.client.delete(f"/api/sets/{created['id']}", headers=headers).status_code == 204
