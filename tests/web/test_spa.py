import pytest


@pytest.fixture
def web(tmp_path, start_api):
    root = tmp_path / "static"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text("<p>interfaz</p>")
    (root / "assets" / "app.js").write_text("codigo")
    (tmp_path / "secreto.txt").write_text("secreto")
    return start_api(static_dir=root).client


@pytest.mark.parametrize("path", ["/", "/sesiones", "/sesiones/12", "/no/existe"])
def test_pages(web, path):
    response = web.get(path)
    assert (response.status_code, response.text) == (200, "<p>interfaz</p>")
    assert "default-src 'self'" in response.headers["content-security-policy"]
    assert response.headers["cache-control"] == "no-cache"


def test_files(web):
    response = web.get("/assets/app.js")
    assert response.text == "codigo"
    assert "immutable" in response.headers["cache-control"]


@pytest.mark.parametrize("path", ["/%2e%2e/secreto.txt", "/assets/%2e%2e/%2e%2e/secreto.txt", "//etc/passwd"])
def test_files_outside_are_not_served(web, path):
    assert web.get(path).text == "<p>interfaz</p>"


@pytest.mark.parametrize("path", ["/api", "/api/nada"])
def test_unknown_api_routes_are_json(web, path):
    response = web.get(path)
    assert (response.status_code, response.json()["code"]) == (404, "not_found")


def test_without_interface(api):
    assert api.client.get("/").status_code == 404
