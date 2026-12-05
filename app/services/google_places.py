import httpx
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError

from app.schemas.pub import Latitude, Longitude, NearbySearch, Pub
from app.utils.distance import haversine_distance

NEARBY_SEARCH_URL = "https://places.googleapis.com/v1/places:searchNearby"
FIELD_MASK = (
    "places.id,places.displayName,places.location,"
    "places.formattedAddress,places.primaryType"
)


class PlacesError(Exception):
    """The Places provider failed to complete the search."""


class PlacesUnavailable(PlacesError):
    """The service is unconfigured or temporarily rate-limited."""


class PlacesTimeout(PlacesError):
    """The Places request timed out."""


class GoogleLocation(BaseModel):
    latitude: Latitude
    longitude: Longitude


class GoogleDisplayName(BaseModel):
    text: str | None = None


class GooglePlace(BaseModel):
    id: str = Field(min_length=1)
    location: GoogleLocation
    display_name: GoogleDisplayName | None = Field(default=None, alias="displayName")
    formatted_address: str | None = Field(default=None, alias="formattedAddress")
    primary_type: str | None = Field(default=None, alias="primaryType")


class GoogleNearbyResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    places: list[GooglePlace] = Field(default_factory=list)


class GooglePlacesService:
    def __init__(self, client: httpx.AsyncClient, api_key: SecretStr) -> None:
        self._client = client
        self._api_key = api_key

    @property
    def configured(self) -> bool:
        key = self._api_key.get_secret_value().strip()
        return bool(key and key.isascii() and key.isprintable())

    async def find_nearby(self, search: NearbySearch) -> list[Pub]:
        api_key = self._api_key.get_secret_value().strip()
        if not self.configured:
            raise PlacesUnavailable("Nearby pub search is not configured.")

        try:
            response = await self._client.post(
                NEARBY_SEARCH_URL,
                headers={"X-Goog-Api-Key": api_key, "X-Goog-FieldMask": FIELD_MASK},
                json={
                    "includedTypes": ["pub", "bar"],
                    "maxResultCount": 20,
                    "rankPreference": "DISTANCE",
                    "languageCode": "en",
                    "locationRestriction": {
                        "circle": {
                            "center": {"latitude": search.lat, "longitude": search.lng},
                            "radius": search.radius,
                        },
                    },
                },
            )
            response.raise_for_status()
            payload = GoogleNearbyResponse.model_validate_json(response.content)
        except httpx.TimeoutException:
            raise PlacesTimeout("Nearby pub search timed out.") from None
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 429:
                raise PlacesUnavailable("Nearby pub search is temporarily rate-limited.") from None
            raise PlacesError("The places provider could not complete the search.") from None
        except httpx.RequestError:
            raise PlacesError("The places provider could not be reached.") from None
        except ValidationError:
            raise PlacesError("The places provider returned an invalid response.") from None

        pubs = [
            Pub(
                id=place.id,
                name=place.display_name.text if place.display_name else None,
                address=place.formatted_address,
                latitude=place.location.latitude,
                longitude=place.location.longitude,
                primary_type=place.primary_type,
                distance_meters=haversine_distance(
                    search.lat, search.lng, place.location.latitude, place.location.longitude
                ),
            )
            for place in payload.places
        ]
        return sorted(pubs, key=lambda pub: pub.distance_meters)
