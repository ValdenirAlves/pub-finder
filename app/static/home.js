import { createLocationTracking, getCurrentLocation } from "./geolocation.js";
import { initializeMap } from "./maps.js";
import { createPubDiscovery } from "./pubs.js";

const mapElement = document.querySelector("#map");
const mapStatus = document.querySelector("#map-status");
const recenterButton = document.querySelector("#recenter-map");

let currentCoordinates = null;
let mapView = null;
let latestPubs = [];
let selectedPubId = null;

const discovery = createPubDiscovery({
    retry: document.querySelector("#retry-search"),
    status: document.querySelector("#search-status"),
    count: document.querySelector("#pub-count"),
    attribution: document.querySelector("#results-attribution"),
    list: document.querySelector("#pub-list"),
    onResults(pubs, fitMap) {
        latestPubs = pubs;
        selectedPubId = null;
        updateMapPubs(fitMap);
    },
    onSelect: selectPub,
});

const tracking = createLocationTracking({
    onPosition(coordinates) {
        showLocation(coordinates);
        discovery.updateLiveLocation(coordinates);
    },
    onPause: discovery.pauseLiveUpdates,
});

function selectPub(id) {
    discovery.cancelMapMovement();
    selectedPubId = id;
    discovery.selectPub(id);
    mapView?.selectPub(id);
}

function updateMapPubs(fitMap = true) {
    if (!mapView) {
        return;
    }
    try {
        mapView.replacePubs(latestPubs, currentCoordinates, selectPub, fitMap);
        if (selectedPubId !== null) {
            mapView.selectPub(selectedPubId);
        }
    } catch {
        showMapError();
    }
}

function showMapError() {
    mapView = null;
    mapElement.hidden = true;
    recenterButton.hidden = true;
    mapStatus.textContent = "The map is unavailable.";
    discovery.restoreLocation();
}

function updateMapLocation() {
    if (!mapView || !currentCoordinates) {
        return;
    }

    try {
        mapView.showLocation(currentCoordinates, !discovery.isExploringArea());
        recenterButton.hidden = false;
    } catch {
        showMapError();
    }
}

async function loadMap() {
    if (!mapElement) {
        return;
    }

    mapStatus.textContent = "Loading Google Maps…";
    mapElement.hidden = false;

    try {
        const view = await initializeMap(mapElement, mapElement.dataset, recenterButton, showMapError);
        if (mapElement.hidden) {
            return;
        }

        mapView = view;
        view.watchArea((center, origin) => {
            if (mapView === view) {
                discovery.moveMap(center, origin);
            }
        });
        view.watchMarkerAvailability((available) => {
            if (!mapElement.hidden) {
                mapStatus.textContent = available === false
                    ? "Map pins are unavailable."
                    : "";
            }
        });
        updateMapLocation();
        updateMapPubs();
    } catch {
        if (!mapElement.hidden) {
            showMapError();
        }
    }
}

function showLocation(coordinates) {
    currentCoordinates = coordinates;
    updateMapLocation();
}

async function detectLocation() {
    let coordinates;
    try {
        ({ coordinates } = await getCurrentLocation());
    } catch {
        coordinates = null;
    }
    if (!coordinates) {
        discovery.locationUnavailable(Boolean(mapElement && !mapElement.hidden));
        return;
    }

    showLocation(coordinates);
    discovery.setLocation(coordinates);
    tracking.setReady();
}

const syncTrackingVisibility = () => tracking.setVisible(!document.hidden);
document.addEventListener("visibilitychange", syncTrackingVisibility);
window.addEventListener("pageshow", syncTrackingVisibility);
window.addEventListener("pagehide", () => tracking.setVisible(false));
const syncConnectivity = () => discovery.setOnline(navigator.onLine);
window.addEventListener("online", syncConnectivity);
window.addEventListener("offline", syncConnectivity);
recenterButton?.addEventListener("click", () => {
    mapView?.recenter(currentCoordinates);
    discovery.restoreLocation();
});
syncTrackingVisibility();
detectLocation();
loadMap();
