const earthRadiusMeters = 6_371_000;

export function haversineDistance(first, second) {
    const toRadians = (degrees) => degrees * Math.PI / 180;
    const latitude = toRadians(first.latitude);
    const otherLatitude = toRadians(second.latitude);
    const halfLatitudeDelta = (otherLatitude - latitude) / 2;
    const halfLongitudeDelta = toRadians(second.longitude - first.longitude) / 2;
    const haversine = Math.sin(halfLatitudeDelta) ** 2
        + Math.cos(latitude) * Math.cos(otherLatitude) * Math.sin(halfLongitudeDelta) ** 2;
    return 2 * earthRadiusMeters * Math.asin(Math.sqrt(Math.min(1, haversine)));
}
