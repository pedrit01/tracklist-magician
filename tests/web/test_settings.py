import os
from pathlib import Path

import pytest

from src.web.settings import SettingsError, check_data_dir, load_settings


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for name in list(os.environ):
        if name.startswith("TLM_"):
            monkeypatch.delenv(name)


def test_defaults():
    settings = load_settings()
    assert settings.data_dir == Path("/data")
    assert settings.port == 8001
    assert settings.allowed_hosts == ("localhost", "127.0.0.1")
    assert settings.max_duration_hours == 6
    assert settings.shazam_min_interval == 13
    assert settings.audd_min_interval == 0.2
    assert settings.audd_api_token is None
    assert settings.audd_price_per_1000 == 5
    assert settings.audd_max_requests == 1000


def test_values_from_environment(monkeypatch):
    monkeypatch.setenv("TLM_ALLOWED_HOSTS", "localhost, Mi-Mac.local")
    monkeypatch.setenv("TLM_MAX_DURATION_HOURS", "2.5")
    settings = load_settings()
    assert settings.allowed_hosts == ("localhost", "mi-mac.local")
    assert settings.max_duration_hours == 2.5


def test_empty_values_use_the_default(monkeypatch):
    monkeypatch.setenv("TLM_AUDD_API_TOKEN", "")
    monkeypatch.setenv("TLM_PORT", "")
    settings = load_settings()
    assert settings.audd_api_token is None
    assert settings.port == 8001


@pytest.mark.parametrize("name, value", [
    ("TLM_MAX_DURATION_HOURS", "abc"),
    ("TLM_PORT", "70000"),
    ("TLM_AUDD_MAX_REQUESTS", "0"),
    ("TLM_ALLOWED_HOSTS", " , "),
])
def test_invalid_value_names_its_variable(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(SettingsError, match=name):
        load_settings()


def test_token_is_never_shown(monkeypatch):
    monkeypatch.setenv("TLM_AUDD_API_TOKEN", "clave-secreta")
    settings = load_settings()
    assert "clave-secreta" not in repr(settings)

    monkeypatch.setenv("TLM_PORT", "abc")
    with pytest.raises(SettingsError) as error:
        load_settings()
    assert "clave-secreta" not in str(error.value)


def test_data_dir_is_created_and_left_empty(tmp_path):
    folder = tmp_path / "nueva" / "data"
    check_data_dir(folder)
    assert list(folder.iterdir()) == []


def test_data_dir_that_cannot_be_written(tmp_path):
    # Un archivo en su lugar falla también como root, que ignora los permisos
    folder = tmp_path / "data"
    folder.write_text("")
    with pytest.raises(SettingsError, match=str(folder)):
        check_data_dir(folder)
