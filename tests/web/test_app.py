import pytest
from fastapi.testclient import TestClient

from src import __version__
from src.web.app import create_app
from src.web.errors import ApiError
from src.web.settings import Settings


@pytest.fixture
def app(tmp_path):
    return create_app(Settings(data_dir=tmp_path))


@pytest.fixture
def client(app):
    return TestClient(app, base_url="http://localhost", raise_server_exceptions=False)


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == __version__
    assert body["downloader_version"]


def test_unknown_route_uses_the_common_format(client):
    response = client.get("/api/nada")
    assert response.status_code == 404
    assert response.json() == {"code": "not_found", "message": "No existe lo que buscas"}


def test_expected_error(app, client):
    @app.get("/prueba")
    def route():
        raise ApiError(409, "busy", "Hay un análisis en curso")

    response = client.get("/prueba")
    assert response.status_code == 409
    assert response.json() == {"code": "busy", "message": "Hay un análisis en curso"}


def test_validation_error_names_the_field(app, client):
    @app.get("/prueba")
    def route(page: int):
        return page

    response = client.get("/prueba", params={"page": "x"})
    assert response.status_code == 422
    assert response.json() == {"code": "invalid_request", "message": "Datos no válidos: page"}


def test_unexpected_error_hides_the_details(app, client):
    @app.get("/prueba")
    def route():
        raise RuntimeError("detalle interno")

    response = client.get("/prueba")
    assert response.status_code == 500
    assert "detalle interno" not in response.text
    assert response.json()["code"] == "internal_error"


def test_start_and_stop(app, tmp_path):
    with TestClient(app, base_url="http://localhost") as client:
        assert client.get("/api/health").status_code == 200
        assert (tmp_path / "tracklist-magician.sqlite3").is_file()
        assert list((tmp_path / "tmp").iterdir()) == []
