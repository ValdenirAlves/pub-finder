from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_METERS = 6_371_000


def haversine_distance(lat: float, lng: float, other_lat: float, other_lng: float) -> float:
    latitude, other_latitude = radians(lat), radians(other_lat)
    half_latitude_delta = (other_latitude - latitude) / 2
    half_longitude_delta = radians(other_lng - lng) / 2
    haversine = (
        sin(half_latitude_delta) ** 2
        + cos(latitude) * cos(other_latitude) * sin(half_longitude_delta) ** 2
    )
    return 2 * EARTH_RADIUS_METERS * asin(sqrt(min(1.0, haversine)))
