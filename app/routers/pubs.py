from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.core.request_security import client_ip
from app.schemas.pub import NearbyPubs, NearbySearch, PubSearchError
from app.services.google_places import GooglePlacesService, PlacesError, PlacesTimeout, PlacesUnavailable

router = APIRouter(prefix="/api/pubs", tags=["pubs"])


def get_places_service(request: Request) -> GooglePlacesService:
    return request.app.state.places_service


@router.get(
    "/nearby",
    summary="Find nearby pubs and bars",
    responses={
        429: {
            "model": PubSearchError,
            "description": "Nearby search limit reached",
            "headers": {"Retry-After": {"schema": {"type": "integer"}, "description": "Seconds until retry"}},
        },
        502: {"model": PubSearchError, "description": "Places provider error"},
        503: {"model": PubSearchError, "description": "Search unavailable or rate-limited"},
        504: {"model": PubSearchError, "description": "Places provider timeout"},
    },
)
async def nearby_pubs(
    request: Request,
    search: Annotated[NearbySearch, Query()],
    places: Annotated[GooglePlacesService, Depends(get_places_service)],
) -> NearbyPubs:
    limiter = request.app.state.nearby_limiter
    if limiter is not None and places.configured:
        retry_after = limiter.reserve(client_ip(request, request.app.state.trusted_proxy_ips))
        if retry_after is not None:
            raise HTTPException(
                status_code=429,
                detail="Too many nearby searches. Please try again later.",
                headers={"Retry-After": str(retry_after)},
            )
    try:
        pubs = await places.find_nearby(search)
    except PlacesUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None
    except PlacesTimeout as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from None
    except PlacesError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from None

    return NearbyPubs(count=len(pubs), radius=search.radius, pubs=pubs)
