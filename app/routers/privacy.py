from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

router = APIRouter(include_in_schema=False)


@router.get("/privacy")
async def privacy() -> FileResponse:
    path = Path(__file__).resolve().parents[1] / "templates" / "privacy.html"
    return FileResponse(path, media_type="text/html")
