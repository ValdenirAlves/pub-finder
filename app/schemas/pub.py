from typing import Annotated

from pydantic import BaseModel, Field

Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]


class NearbySearch(BaseModel):
    lat: Latitude
    lng: Longitude
    radius: int = Field(default=2000, ge=500, le=5000, description="Search radius in metres")


class Pub(BaseModel):
    id: str
    name: str | None
    address: str | None
    latitude: Latitude
    longitude: Longitude
    primary_type: str | None
    distance_meters: float


class NearbyPubs(BaseModel):
    count: int
    radius: int
    pubs: list[Pub]


class PubSearchError(BaseModel):
    detail: str
