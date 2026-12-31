"""Comprobación de estado que usa Docker."""

from urllib.parse import urlsplit

import pytest

from src.web import healthcheck
from src.web.settings import Settings


@pytest.mark.parametrize("hosts", ["localhost,127.0.0.1", "mi-mac.local"])
def test_the_service_accepts_its_own_check(start_api, hosts):
    api = start_api(allowed_hosts=hosts)
    request = healthcheck.health_request(Settings(allowed_hosts=hosts))
    response = api.client.get(urlsplit(request.full_url).path, headers=dict(request.header_items()))
    assert response.status_code == 200


def test_fails_when_nothing_answers(monkeypatch):
    monkeypatch.setenv("TLM_PORT", "1")
    with pytest.raises(SystemExit, match="no responde"):
        healthcheck.main()
