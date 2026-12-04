const irelandCenter = { lat: 53.41, lng: -8.24 };
const locationZoom = 16;
const locationBlue = "#1a73e8";

let mapInitialization;

function loadMapsApi(apiKey, onAuthenticationFailure) {
    return new Promise((resolve, reject) => {
        const script = document.createElement("script");
        const url = new URL("https://maps.googleapis.com/maps/api/js");
        url.search = new URLSearchParams({
            key: apiKey,
            loading: "async",
            callback: "pubFinderMapsReady",
        });

        const timeout = window.setTimeout(() => {
            reject(new Error("Google Maps loading timed out."));
        }, 15000);

        window.pubFinderMapsReady = () => {
            window.clearTimeout(timeout);
            resolve(window.google?.maps);
        };
        window.gm_authFailure = () => {
            window.clearTimeout(timeout);
            reject(new Error("Google Maps authorization failed."));
            onAuthenticationFailure();
        };
        script.onerror = () => {
            window.clearTimeout(timeout);
            reject(new Error("Google Maps script could not load."));
        };
        script.async = true;
        script.src = url.href;
        document.head.append(script);
    });
}

async function createMap(element, { apiKey, mapId }, recenterButton, onAuthenticationFailure) {
    const maps = await loadMapsApi(apiKey, onAuthenticationFailure);
    const [
        { Map: GoogleMap, Circle, InfoWindow },
        { AdvancedMarkerElement },
        { ControlPosition, LatLngBounds },
    ] = await Promise.all([
        maps.importLibrary("maps"),
        maps.importLibrary("marker"),
        maps.importLibrary("core"),
    ]);

    const navigationPosition = ControlPosition.INLINE_END_BLOCK_END;
    const map = new GoogleMap(element, {
        center: irelandCenter,
        zoom: 7,
        mapId,
        mapTypeControl: false,
        streetViewControl: false,
        fullscreenControl: false,
        rotateControl: false,
        zoomControl: true,
        zoomControlOptions: { position: navigationPosition },
        cameraControlOptions: { position: navigationPosition },
    });
    map.controls[navigationPosition].push(recenterButton);

    const marker = new AdvancedMarkerElement({
        title: "Your location",
        anchorTop: "-50%",
    });
    const locationDot = document.createElement("span");
    locationDot.className = "user-location-dot";
    locationDot.setAttribute("aria-hidden", "true");
    marker.append(locationDot);
    const accuracyCircle = new Circle({
        clickable: false,
        fillColor: locationBlue,
        fillOpacity: 0.18,
        strokeColor: locationBlue,
        strokeOpacity: 0.55,
        strokeWeight: 2,
    });
    const pubMarkers = new Map();
    const pubInfo = new InfoWindow({ disableAutoPan: true });
    let selectedPub = null;
    let hasUserLocation = false;
    let programmaticMovement = true;

    function readCenter() {
        const center = map.getCenter();
        if (!center) {
            return null;
        }
        const longitude = center.lng();
        return {
            latitude: center.lat(),
            longitude: Math.abs(longitude) <= 180 ? longitude : ((longitude + 180) % 360 + 360) % 360 - 180,
        };
    }

    function moveCamera(move) {
        programmaticMovement = true;
        move();
    }

    function recenter({ latitude, longitude }) {
        moveCamera(() => {
            map.setCenter({ lat: latitude, lng: longitude });
            map.setZoom(locationZoom);
        });
    }

    function selectPub(id) {
        const entry = pubMarkers.get(id);
        if (!entry) {
            return;
        }

        selectedPub?.icon.classList.remove("pub-map-pin-selected");
        if (selectedPub) {
            selectedPub.marker.zIndex = 0;
        }
        selectedPub = entry;
        entry.icon.classList.add("pub-map-pin-selected");
        entry.marker.zIndex = 1;
        moveCamera(() => map.setCenter(entry.marker.position));

        const details = document.createElement("div");
        details.className = "pub-map-details";
        const name = document.createElement("strong");
        name.textContent = entry.pub.name || "Unnamed pub";
        const address = document.createElement("div");
        address.textContent = entry.pub.address || "Address unavailable";
        details.append(name, address);
        pubInfo.setContent(details);
        pubInfo.open({ map, anchor: entry.marker, shouldFocus: false });
    }

    function replacePubs(pubs, coordinates, onSelect, fitMap = true) {
        pubInfo.close();
        for (const entry of pubMarkers.values()) {
            entry.marker.map = null;
        }
        pubMarkers.clear();
        selectedPub = null;

        const bounds = fitMap ? new LatLngBounds() : null;
        if (bounds && coordinates) {
            bounds.extend({ lat: coordinates.latitude, lng: coordinates.longitude });
        }
        for (const pub of pubs) {
            if (pubMarkers.has(pub.id)) {
                continue;
            }
            const position = { lat: pub.latitude, lng: pub.longitude };
            const pubMarker = new AdvancedMarkerElement({
                map,
                position,
                title: pub.name || "Unnamed pub",
                gmpClickable: true,
                zIndex: 0,
            });
            const icon = document.createElement("span");
            icon.className = "pub-map-pin";
            icon.textContent = "🍺";
            icon.setAttribute("aria-hidden", "true");
            pubMarker.append(icon);
            pubMarker.addEventListener("gmp-click", () => onSelect(pub.id));
            pubMarkers.set(pub.id, { marker: pubMarker, icon, pub });
            bounds?.extend(position);
        }
        if (bounds && pubs.length && !bounds.getNorthEast().equals(bounds.getSouthWest())) {
            moveCamera(() => map.fitBounds(bounds, 52));
        }
    }

    return {
        showLocation(coordinates, centerMap = true) {
            const center = { lat: coordinates.latitude, lng: coordinates.longitude };
            marker.position = center;
            marker.map = map;
            accuracyCircle.setOptions({ center, radius: coordinates.accuracy, map });
            if (!hasUserLocation) {
                hasUserLocation = true;
                if (centerMap) {
                    recenter(coordinates);
                }
            }
        },
        recenter,
        replacePubs,
        selectPub,
        watchArea(onMove) {
            let previousCenter = readCenter();
            let origin = previousCenter;
            // A camera command that did not move the map might never emit idle.
            for (const event of ["pointerdown", "keydown", "wheel"]) {
                element.addEventListener(event, () => {
                    programmaticMovement = false;
                }, { capture: true, passive: true });
            }
            map.addListener("idle", () => {
                const center = readCenter();
                if (!center) {
                    return;
                }
                if (programmaticMovement || !previousCenter) {
                    origin = center;
                    programmaticMovement = false;
                } else if (center.latitude !== previousCenter.latitude
                    || center.longitude !== previousCenter.longitude) {
                    onMove(center, origin);
                }
                previousCenter = center;
            });
        },
        watchMarkerAvailability(onChange) {
            const report = () => onChange(map.getMapCapabilities().isAdvancedMarkersAvailable);
            map.addListener("mapcapabilities_changed", report);
            report();
        },
    };
}

export function initializeMap(element, config, recenterButton, onAuthenticationFailure) {
    mapInitialization ??= createMap(element, config, recenterButton, onAuthenticationFailure);
    return mapInitialization;
}
