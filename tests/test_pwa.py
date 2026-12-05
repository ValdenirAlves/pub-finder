import struct

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, base_url="http://localhost")


def test_manifest() -> None:
    response = client.get("/manifest.webmanifest")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/manifest+json"
    manifest = response.json()
    assert manifest["name"] == "PubFinder Ireland"
    assert manifest["short_name"] == "PubFinder"
    assert manifest["description"] == "Automatically discover nearby pubs wherever you go."
    assert manifest["id"] == manifest["scope"] == manifest["start_url"] == "/"
    assert manifest["display"] == "standalone"
    assert manifest["orientation"] == "any"
    assert manifest["background_color"] == manifest["theme_color"] == "#0d3025"
    assert {(icon["src"], icon["sizes"], icon["type"], icon["purpose"]) for icon in manifest["icons"]} == {
        ("/static/icons/icon-192.png", "192x192", "image/png", "any"),
        ("/static/icons/icon-512.png", "512x512", "image/png", "any"),
        ("/static/icons/icon-maskable-512.png", "512x512", "image/png", "maskable"),
    }


@pytest.mark.parametrize(
    ("name", "size"),
    [
        ("icon-192.png", 192),
        ("icon-512.png", 512),
        ("icon-maskable-512.png", 512),
        ("apple-touch-icon.png", 180),
    ],
)
def test_pwa_icon(name: str, size: int) -> None:
    response = client.get(f"/static/icons/{name}")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content.startswith(b"\x89PNG\r\n\x1a\n")
    assert struct.unpack_from(">II", response.content, 16) == (size, size)


def test_service_worker_scope_and_cache_headers() -> None:
    response = client.get("/service-worker.js")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/javascript")
    assert response.headers["service-worker-allowed"] == "/"
    assert response.headers["cache-control"] == "no-cache"


def test_home_links_pwa_resources_without_caching_dynamic_html() -> None:
    response = client.get("/")

    assert response.headers["cache-control"] == "no-store"
    assert 'rel="manifest" href="/manifest.webmanifest"' in response.text
    assert 'rel="apple-touch-icon" sizes="180x180"' in response.text
    assert 'name="theme-color" content="#0d3025"' in response.text
    assert 'id="install-app" type="button" hidden' in response.text
    assert "/static/pwa.js" in response.text


def test_offline_fallback_is_static() -> None:
    response = client.get("/static/offline.html")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "You're offline" in response.text
    assert 'href="/"' in response.text
    assert "data-api-key" not in response.text
