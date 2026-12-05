from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main
from app.core.settings import Settings

client = TestClient(main.app, base_url="http://localhost")


@pytest.fixture(autouse=True)
def isolate_maps_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_MAPS_MAP_ID", raising=False)
    monkeypatch.delenv("GOOGLE_PLACES_API_KEY", raising=False)
    monkeypatch.setattr(main, "settings", Settings(_env_file=None))


def test_home_renders_index() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.template.name == "index.html"
    assert "PubFinder Ireland" in response.text
    assert "Find your next pint." in response.text
    assert "The map is unavailable." in response.text
    assert "data-api-key" not in response.text
    assert 'id="location-coordinates"' not in response.text
    assert '<script type="module"' in response.text
    for asset in ("/static/styles.css", "/static/home.js"):
        assert asset in response.text
        assert client.get(asset).status_code == 200
    for module in ("geolocation.js", "maps.js", "pubs.js", "pub-search.js", "distance.js"):
        assert client.get(f"/static/{module}").status_code == 200


def test_home_renders_compact_results_and_contextual_retry() -> None:
    html = client.get("/").text

    assert "Pubs in this area" in html
    assert 'id="pub-count" role="status"' in html
    assert 'id="search-status" role="status"' in html
    assert 'id="retry-search" hidden' in html
    assert 'id="pub-list"' in html


def test_home_omits_manual_controls_and_technical_readouts() -> None:
    html = client.get("/").text

    for element in (
        "find-pubs", "search-radius", "live-location", "location-accuracy",
        "tracking-status", "last-search", "results-source", "location-status",
    ):
        assert f'id="{element}"' not in html
    assert "straight line" not in html


@pytest.mark.parametrize(
    ("map_id", "expected_map_id"),
    [("  custom-map-id  ", "custom-map-id"), ("   ", "DEMO_MAP_ID")],
)
def test_home_exposes_browser_maps_config(
    monkeypatch: pytest.MonkeyPatch, map_id: str, expected_map_id: str
) -> None:
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "  test-browser-key  ")
    monkeypatch.setenv("GOOGLE_MAPS_MAP_ID", map_id)
    monkeypatch.setattr(main, "settings", Settings(_env_file=None))

    response = client.get("/")

    assert response.status_code == 200
    assert 'data-api-key="test-browser-key"' in response.text
    assert f'data-map-id="{expected_map_id}"' in response.text
    assert 'id="recenter-map" aria-label="Recenter on my location"' in response.text
    assert 'title="Recenter on my location" hidden' in response.text
    assert 'id="search-map-area"' not in response.text


def test_dotenv_config_respects_environment_and_keeps_server_credentials_private(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "GOOGLE_MAPS_API_KEY=test-dotenv-key\n"
        "GOOGLE_MAPS_MAP_ID=test-dotenv-map\n"
        "GOOGLE_PLACES_API_KEY=test-server-only-key\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "test-environment-key")
    monkeypatch.setattr(main, "settings", Settings(_env_file=env_file))

    response = client.get("/")

    assert response.status_code == 200
    assert 'data-api-key="test-environment-key"' in response.text
    assert 'data-map-id="test-dotenv-map"' in response.text
    assert "test-dotenv-key" not in response.text
    assert "test-server-only-key" not in response.text


def test_home_treats_blank_key_as_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "   ")
    monkeypatch.setenv("GOOGLE_MAPS_MAP_ID", "test-map-id")
    monkeypatch.setattr(main, "settings", Settings(_env_file=None))

    response = client.get("/")

    assert response.status_code == 200
    assert "The map is unavailable." in response.text
    assert "test-map-id" not in response.text


def test_health_returns_ok() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
