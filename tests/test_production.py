import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from functools import partial

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import main
from app.core import rate_limit
from app.core.settings import Settings

NEARBY = "/api/pubs/nearby?lat=53.35&lng=-6.26"


@pytest.fixture
def clock(monkeypatch):
    class Clock(datetime):
        instant = datetime(2026, 12, 12, 10, 0, 15, tzinfo=UTC)

        @classmethod
        def now(cls, tz=None):
            return cls.instant

    monkeypatch.setattr(rate_limit, "datetime", Clock)
    return Clock


@pytest.fixture
def setup_search(monkeypatch, clock):
    calls = []

    async def upstream(request):
        calls.append(request)
        await asyncio.sleep(0.01)
        return httpx.Response(200, json={})

    def create(*, peer="198.51.100.4", handler=upstream, **overrides):
        config = Settings(_env_file=None, google_places_api_key="test-key", **overrides)
        monkeypatch.setattr(
            main, "AsyncClient", partial(httpx.AsyncClient, transport=httpx.MockTransport(handler))
        )
        return TestClient(main.create_app(config), base_url="http://localhost", client=(peer, 1234))

    return create, calls


def test_per_ip_and_untrusted_forwarded_headers(setup_search, clock):
    create, calls = setup_search
    with create(rate_limit_per_ip_per_minute=1, trusted_proxy_ips=["192.0.2.10"]) as client:
        assert client.get(NEARBY, headers={"X-Forwarded-For": "203.0.113.1"}).status_code == 200
        blocked = client.get(NEARBY, headers={"X-Forwarded-For": "203.0.113.2"})
        assert blocked.status_code == 429
        assert blocked.headers["retry-after"] == "45"
        assert blocked.headers["cache-control"] == "no-store"
        assert blocked.json() == {"detail": "Too many nearby searches. Please try again later."}
        assert len(calls) == 1
        clock.instant += timedelta(minutes=1)
        assert client.get(NEARBY).status_code == 200


def test_trusted_proxy_uses_rightmost_untrusted_address(setup_search):
    create, calls = setup_search
    with create(peer="192.0.2.10", trusted_proxy_ips=["192.0.2.0/28"], rate_limit_per_ip_per_minute=1) as client:
        def search(chain):
            return client.get(NEARBY, headers={"X-Forwarded-For": chain})

        assert search("203.0.113.1, 198.51.100.4, 192.0.2.11").status_code == 200
        assert search("203.0.113.2, 198.51.100.4, 192.0.2.11").status_code == 429
        assert search("198.51.100.5").status_code == 200
        assert search("203.0.113.1, malformed").status_code == 200
        assert search("203.0.113.2, malformed").status_code == 429
        assert len(calls) == 3


def test_global_daily_limit_and_utc_rollover(setup_search, clock):
    create, calls = setup_search
    clock.instant = datetime(2026, 12, 12, 23, 59, 43, tzinfo=UTC)
    with create(peer="192.0.2.10", trusted_proxy_ips=["192.0.2.10"], rate_limit_global_per_day=1) as client:
        assert client.get(NEARBY, headers={"X-Forwarded-For": "203.0.113.1"}).status_code == 200
        blocked = client.get(NEARBY, headers={"X-Forwarded-For": "203.0.113.2"})
        assert blocked.status_code == 429
        assert blocked.headers["retry-after"] == "17"
        clock.instant += timedelta(seconds=17)
        assert client.get(NEARBY).status_code == 200
        assert len(calls) == 2


def test_monthly_limit_survives_daily_reset_and_rolls_over_at_new_year(setup_search, clock):
    create, calls = setup_search
    clock.instant = datetime(2026, 12, 30, 23, 59, 10, tzinfo=UTC)
    with create(rate_limit_global_per_day=1, rate_limit_global_per_month=1) as client:
        assert client.get(NEARBY).status_code == 200
        blocked = client.get(NEARBY)
        assert blocked.headers["retry-after"] == str(24 * 3600 + 50)
        clock.instant += timedelta(minutes=1)
        assert client.get(NEARBY).status_code == 429
        clock.instant = datetime(2027, 1, 1, tzinfo=UTC)
        assert client.get(NEARBY).status_code == 200
        assert len(calls) == 2


def test_atomic_limit_under_concurrent_http_requests(setup_search):
    create, calls = setup_search
    with create(rate_limit_global_per_day=3) as client, ThreadPoolExecutor(max_workers=12) as pool:
        statuses = list(pool.map(lambda _: client.get(NEARBY).status_code, range(16)))

    assert statuses.count(200) == len(calls) == 3
    assert statuses.count(429) == 13


def test_invalid_parameters_and_other_routes_do_not_consume_quota(setup_search):
    create, calls = setup_search
    with create(rate_limit_global_per_day=1) as client:
        invalid = client.get("/api/pubs/nearby?lat=91&lng=0")
        assert invalid.status_code == 422
        assert invalid.headers["cache-control"] == "no-store"
        for path in ("/health", "/privacy", "/manifest.webmanifest", "/service-worker.js", "/static/styles.css"):
            assert client.get(path).status_code == 200
        assert client.get(NEARBY).status_code == 200
        assert client.get(NEARBY).status_code == 429
        assert client.get("/health").status_code == 200
        assert len(calls) == 1


def test_failed_upstream_attempt_consumes_quota(setup_search):
    create, calls = setup_search

    def fail(request):
        calls.append(request)
        return httpx.Response(503)

    with create(handler=fail, rate_limit_global_per_day=1) as client:
        assert client.get(NEARBY).status_code == 502
        assert client.get(NEARBY).status_code == 429
    assert len(calls) == 1


def test_disabled_limiter(setup_search):
    create, calls = setup_search
    with create(rate_limit_enabled=False, rate_limit_global_per_day=1) as client:
        assert client.get(NEARBY).status_code == 200
        assert client.get(NEARBY).status_code == 200
    assert len(calls) == 2


def test_bucket_capacity_and_expiry(monkeypatch, clock):
    monkeypatch.setattr(rate_limit, "MAX_CLIENT_BUCKETS", 2)
    limiter = rate_limit.NearbyRateLimiter(4, 100, 100)
    assert limiter.reserve("198.51.100.1") is None
    assert limiter.reserve("198.51.100.2") is None
    assert limiter.reserve("198.51.100.3") == 45
    assert limiter.reserve("198.51.100.2") is None
    clock.instant += timedelta(minutes=1)
    assert limiter.reserve("198.51.100.3") is None


def test_settings_load_environment(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "false")
    monkeypatch.setenv("RATE_LIMIT_PER_IP_PER_MINUTE", "3")
    monkeypatch.setenv("RATE_LIMIT_GLOBAL_PER_DAY", "8")
    monkeypatch.setenv("RATE_LIMIT_GLOBAL_PER_MONTH", "21")
    monkeypatch.setenv("TRUSTED_HOSTS", '["Pubs.Example"]')
    monkeypatch.setenv("TRUSTED_PROXY_IPS", '["192.0.2.0/28"]')
    config = Settings(_env_file=None)
    assert config.app_env == "production" and not config.rate_limit_enabled
    assert (config.rate_limit_per_ip_per_minute, config.rate_limit_global_per_day, config.rate_limit_global_per_month) == (3, 8, 21)
    assert config.trusted_hosts == ["pubs.example"]
    assert list(map(str, config.trusted_proxy_ips)) == ["192.0.2.0/28"]


@pytest.mark.parametrize("overrides", [
    {"app_env": "staging"},
    {"rate_limit_enabled": "maybe"},
    {"rate_limit_per_ip_per_minute": 0},
    {"rate_limit_global_per_day": -1},
    {"rate_limit_global_per_month": 0},
    {"trusted_hosts": ["*"]},
    {"trusted_hosts": ["https://example.test"]},
    {"trusted_proxy_ips": ["0.0.0.0/0"]},
    {"trusted_proxy_ips": ["*"]},
])
def test_invalid_configuration(overrides):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **overrides)


@pytest.mark.parametrize(("environment", "expected"), [("development", 200), ("production", 404)])
def test_docs_environment_and_trusted_host(environment, expected):
    config = Settings(_env_file=None, app_env=environment, trusted_hosts=["pubs.example"])
    client = TestClient(main.create_app(config), base_url="https://pubs.example")

    assert client.get("/health", headers={"Host": "spoofed.example"}).status_code == 400
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == expected

    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert response.headers["permissions-policy"] == "geolocation=(self)"
    assert response.headers["x-frame-options"] == "DENY"
    assert 'href="/privacy"' in response.text
    assert 'src="/static/home.js"' in response.text
    privacy = client.get("/privacy")
    assert privacy.status_code == 200
    assert "Privacy Policy" in privacy.text
    assert "Google Places" in privacy.text


def test_production_unhandled_errors_hide_internal_details():
    application = main.create_app(Settings(_env_file=None, app_env="production"))

    @application.get("/test-uncaught")
    async def fail():
        raise RuntimeError("private diagnostic detail")

    client = TestClient(application, base_url="http://localhost", raise_server_exceptions=False)
    response = client.get("/test-uncaught")

    assert response.status_code == 500
    assert response.text == "Internal Server Error"
