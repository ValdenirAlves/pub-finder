import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from httpx import AsyncClient, Timeout

from app.core.access_logging import OmitAccessQueryString
from app.core.settings import Settings
from app.routers.pubs import router as pubs_router
from app.routers.pwa import router as pwa_router
from app.services.google_places import GooglePlacesService

APP_DIR = Path(__file__).resolve().parent

settings = Settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    access_logger = logging.getLogger("uvicorn.access")
    query_filter = OmitAccessQueryString()
    access_logger.addFilter(query_filter)
    try:
        async with AsyncClient(timeout=Timeout(5.0, connect=2.0)) as client:
            app.state.places_service = GooglePlacesService(client, settings.google_places_api_key)
            yield
    finally:
        access_logger.removeFilter(query_filter)


app = FastAPI(title="PubFinder Ireland", lifespan=lifespan)
app.include_router(pubs_router)
app.include_router(pwa_router)
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")
templates = Jinja2Templates(directory=APP_DIR / "templates")


@app.get("/", response_class=HTMLResponse)
async def home(request: Request) -> HTMLResponse:
    maps_key = settings.google_maps_api_key.get_secret_value().strip()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        headers={"Cache-Control": "no-store"},
        context={
            "maps_key": maps_key,
            "maps_id": settings.google_maps_map_id.strip() or "DEMO_MAP_ID",
        },
    )


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
