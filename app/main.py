import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from httpx import AsyncClient, Timeout
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.core.access_logging import OmitAccessQueryString
from app.core.rate_limit import NearbyRateLimiter
from app.core.request_security import SecurityHeadersMiddleware
from app.core.settings import Settings
from app.routers.privacy import router as privacy_router
from app.routers.pubs import router as pubs_router
from app.routers.pwa import router as pwa_router
from app.services.google_places import GooglePlacesService

APP_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=APP_DIR / "templates")

settings = Settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    config = app.state.settings or settings
    app.state.trusted_proxy_ips = config.trusted_proxy_ips
    app.state.nearby_limiter = (
        NearbyRateLimiter(
            config.rate_limit_per_ip_per_minute,
            config.rate_limit_global_per_day,
            config.rate_limit_global_per_month,
        )
        if config.rate_limit_enabled else None
    )
    access_logger = logging.getLogger("uvicorn.access")
    query_filter = OmitAccessQueryString()
    access_logger.addFilter(query_filter)
    try:
        async with AsyncClient(timeout=Timeout(5.0, connect=2.0)) as client:
            app.state.places_service = GooglePlacesService(client, config.google_places_api_key)
            yield
    finally:
        access_logger.removeFilter(query_filter)


async def home(request: Request) -> HTMLResponse:
    config = request.app.state.settings or settings
    maps_key = config.google_maps_api_key.get_secret_value().strip()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        headers={"Cache-Control": "no-store"},
        context={
            "maps_key": maps_key,
            "maps_id": config.google_maps_map_id.strip() or "DEMO_MAP_ID",
        },
    )


async def health() -> dict[str, str]:
    return {"status": "ok"}


def create_app(config: Settings | None = None) -> FastAPI:
    startup_config = config or settings
    production = startup_config.app_env == "production"
    application = FastAPI(
        title="PubFinder Ireland",
        lifespan=lifespan,
        docs_url=None if production else "/docs",
        redoc_url=None if production else "/redoc",
        openapi_url=None if production else "/openapi.json",
    )
    application.state.settings = config
    application.add_middleware(TrustedHostMiddleware, allowed_hosts=startup_config.trusted_hosts, www_redirect=False)
    application.add_middleware(SecurityHeadersMiddleware)
    application.add_api_route("/", home, methods=["GET"], response_class=HTMLResponse)
    application.add_api_route("/health", health, methods=["GET"])
    application.include_router(pubs_router)
    application.include_router(pwa_router)
    application.include_router(privacy_router)
    application.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")
    return application


app = create_app()
