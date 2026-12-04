from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

PWA_DIR = Path(__file__).resolve().parents[1] / "pwa"
router = APIRouter(include_in_schema=False)


@router.get("/manifest.webmanifest")
async def manifest() -> FileResponse:
    return FileResponse(PWA_DIR / "manifest.webmanifest", media_type="application/manifest+json")


@router.get("/service-worker.js")
async def service_worker() -> FileResponse:
    return FileResponse(
        PWA_DIR / "service-worker.js",
        media_type="text/javascript",
        headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"},
    )
