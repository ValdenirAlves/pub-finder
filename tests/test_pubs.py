import json
import logging
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from functools import partial

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main
from app.core.settings import Settings
from app.utils.distance import haversine_distance

NEARBY_PATH = "/api/pubs/nearby"
SEARCH_PARAMS = {"lat": 53.35, "lng": -6.26}
TEST_API_KEY = "test-places-key"


@pytest.fixture
def places_client(
    monkeypatch: pytest.MonkeyPatch,
) -> Callable[..., AbstractContextManager[TestClient]]:
    @contextmanager
    def create_client(
        handler: Callable[[httpx.Request], httpx.Response], *, api_key: str = TEST_API_KEY
    ) -> Iterator[TestClient]:
        monkeypatch.setenv("GOOGLE_PLACES_API_KEY", api_key)
        monkeypatch.setattr(main, "settings", Settings(_env_file=None))
        monkeypatch.setattr(
            main, "AsyncClient", partial(httpx.AsyncClient, transport=httpx.MockTransport(handler))
        )
        with TestClient(main.app, base_url="http://localhost") as client:
            yield client

    return create_client


def unexpected_request(_: httpx.Request) -> httpx.Response:
    pytest.fail("The Places API should not be called for this request.")


def test_search_transforms_and_sorts_places(places_client):
    def google_response(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert str(request.url) == "https://places.googleapis.com/v1/places:searchNearby"
        assert request.headers["X-Goog-Api-Key"] == TEST_API_KEY
        assert request.headers["X-Goog-FieldMask"].split(",") == [
            "places.id",
            "places.displayName",
            "places.location",
            "places.formattedAddress",
            "places.primaryType",
        ]
        assert json.loads(request.content) == {
            "includedTypes": ["pub", "bar"],
            "maxResultCount": 20,
            "rankPreference": "DISTANCE",
            "languageCode": "en",
            "locationRestriction": {
                "circle": {
                    "center": {"latitude": 53.35, "longitude": -6.26},
                    "radius": 1500,
                }
            },
        }
        return httpx.Response(
            200,
            json={
                "places": [
                    {"id": "far", "location": {"latitude": 53.36, "longitude": -6.26}},
                    {
                        "id": "near",
                        "displayName": {"text": "The Example Pub", "languageCode": "en"},
                        "location": {"latitude": 53.351, "longitude": -6.26},
                        "formattedAddress": "Dublin, Ireland",
                        "primaryType": "pub",
                    },
                ]
            },
        )

    with places_client(google_response) as client:
        response = client.get(NEARBY_PATH, params={**SEARCH_PARAMS, "radius": 1500})

    assert response.status_code == 200
    data = response.json()
    assert data == {
        "count": 2,
        "radius": 1500,
        "pubs": [
            {
                "id": "near",
                "name": "The Example Pub",
                "latitude": 53.351,
                "longitude": -6.26,
                "address": "Dublin, Ireland",
                "primary_type": "pub",
                "distance_meters": pytest.approx(111.195, abs=0.001),
            },
            {
                "id": "far",
                "name": None,
                "latitude": 53.36,
                "longitude": -6.26,
                "address": None,
                "primary_type": None,
                "distance_meters": pytest.approx(1111.949, abs=0.001),
            },
        ],
    }


@pytest.mark.parametrize("payload", [{}, {"places": []}])
def test_empty_results_and_default_radius(places_client, payload):
    def google_response(request: httpx.Request) -> httpx.Response:
        assert json.loads(request.content)["locationRestriction"]["circle"]["radius"] == 2000
        return httpx.Response(200, json=payload)

    with places_client(google_response) as client:
        response = client.get(NEARBY_PATH, params=SEARCH_PARAMS)

    assert response.status_code == 200
    assert response.json() == {"count": 0, "radius": 2000, "pubs": []}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("lat", -90.01), ("lat", 90.01), ("lat", "nan"),
        ("lng", -180.01), ("lng", 180.01), ("lng", "inf"),
        ("radius", 499), ("radius", 5001), ("radius", 500.5),
    ],
)
def test_invalid_query(places_client, field, value):
    with places_client(unexpected_request) as client:
        response = client.get(NEARBY_PATH, params={**SEARCH_PARAMS, field: value})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", field]


def test_missing_api_key(places_client):
    with places_client(unexpected_request, api_key="") as client:
        response = client.get(NEARBY_PATH, params=SEARCH_PARAMS)
        assert client.get("/health").status_code == 200

    assert response.status_code == 503
    assert response.json() == {"detail": "Nearby pub search is not configured."}


@pytest.mark.parametrize(
    ("upstream_status", "status", "detail"),
    [
        (401, 502, "The places provider could not complete the search."),
        (403, 502, "The places provider could not complete the search."),
        (429, 503, "Nearby pub search is temporarily rate-limited."),
        (500, 502, "The places provider could not complete the search."),
    ],
)
def test_upstream_http_error(places_client, caplog, upstream_status, status, detail):
    def google_response(_: httpx.Request) -> httpx.Response:
        return httpx.Response(upstream_status, json={"error": {"message": TEST_API_KEY}})

    with places_client(google_response) as client:
        response = client.get(NEARBY_PATH, params=SEARCH_PARAMS)

    assert response.status_code == status
    assert response.json() == {"detail": detail}
    assert TEST_API_KEY not in caplog.text


@pytest.mark.parametrize(
    ("error", "status", "detail"),
    [
        (httpx.ReadTimeout, 504, "Nearby pub search timed out."),
        (httpx.ConnectError, 502, "The places provider could not be reached."),
    ],
)
def test_transport_error(places_client, error, status, detail):
    def google_response(request: httpx.Request) -> httpx.Response:
        raise error("simulated network error", request=request)

    with places_client(google_response) as client:
        response = client.get(NEARBY_PATH, params=SEARCH_PARAMS)

    assert response.status_code == status
    assert response.json() == {"detail": detail}


@pytest.mark.parametrize(
    "content",
    [b"invalid JSON", b'{"places":null}', b'{"places":[{"id":"broken"}]}', b'{"error":{}}'],
)
def test_malformed_google_response(places_client, content):
    with places_client(lambda _: httpx.Response(200, content=content)) as client:
        response = client.get(NEARBY_PATH, params=SEARCH_PARAMS)

    assert response.status_code == 502
    assert response.json() == {"detail": "The places provider returned an invalid response."}


@pytest.mark.parametrize(
    ("coordinates", "expected_meters"),
    [
        ((53.35, -6.26, 53.35, -6.26), 0),
        ((0, 0, 0, 1), 111194.927),
        ((0, 179.5, 0, -179.5), 111194.927),
        ((0, 0, 0, 180), 20015086.796),
    ],
)
def test_haversine_distance(coordinates, expected_meters):
    assert haversine_distance(*coordinates) == pytest.approx(expected_meters, abs=0.001)


def test_swagger_contract(places_client):
    with places_client(unexpected_request) as client:
        assert client.get("/docs").status_code == 200
        schema = client.get("/openapi.json").json()["paths"][NEARBY_PATH]["get"]

    assert [field["name"] for field in schema["parameters"]] == ["lat", "lng", "radius"]
    assert schema["parameters"][2]["schema"]["default"] == 2000
    assert set(schema["responses"]) == {"200", "422", "429", "502", "503", "504"}


def test_uvicorn_access_logging_omits_ip_and_coordinates(places_client, caplog):
    logger = logging.getLogger("uvicorn.access")
    with places_client(unexpected_request), caplog.at_level(logging.INFO, logger="uvicorn.access"):
        logger.info(
            '%s - "%s %s HTTP/%s" %d',
            "127.0.0.1:49152",
            "GET",
            f"{NEARBY_PATH}?lat=53.35001&lng=-6.26001&radius=2000",
            "1.1",
            200,
        )

    assert f"GET {NEARBY_PATH} HTTP/1.1" in caplog.text
    assert "127.0.0.1" not in caplog.text
    assert "53.35001" not in caplog.text
    assert "-6.26001" not in caplog.text
