from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.schemas.pub import NearbyPubs, NearbySearch, PubSearchError
from app.services.google_places import GooglePlacesService, PlacesError, PlacesTimeout, PlacesUnavailable

router = APIRouter(prefix="/api/pubs", tags=["pubs"])


def get_places_service(request: Request) -> GooglePlacesService:
    return request.app.state.places_service


@router.get(
    "/nearby",
    summary="Find nearby pubs and bars",
    responses={
        502: {"model": PubSearchError, "description": "Places provider error"},
        503: {"model": PubSearchError, "description": "Search unavailable or rate-limited"},
        504: {"model": PubSearchError, "description": "Places provider timeout"},
    },
)
async def nearby_pubs(
    search: Annotated[NearbySearch, Query()],
    places: Annotated[GooglePlacesService, Depends(get_places_service)],
) -> NearbyPubs:
    try:
        pubs = await places.find_nearby(search)
    except PlacesUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None
    except PlacesTimeout as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from None
    except PlacesError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from None

    return NearbyPubs(count=len(pubs), radius=search.radius, pubs=pubs)
