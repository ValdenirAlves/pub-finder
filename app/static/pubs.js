import { haversineDistance } from "./distance.js";
import { searchFailureMessage, searchNearby } from "./pub-search.js";

const maxSearchResults = 20;
const searchRadiusMeters = 5000;
const minimumMovementMeters = 200;
const maximumLiveAccuracyMeters = 100;
const automaticSearchIntervalMs = 60_000;
const minimumAreaMovementMeters = 300;
const areaDebounceMs = 1500;
const areaSearchIntervalMs = 5000;

function directionsUrl(pub) {
    const url = new URL("https://www.google.com/maps/dir/");
    url.searchParams.set("api", "1");
    url.searchParams.set("destination", `${pub.latitude},${pub.longitude}`);
    if (pub.id) {
        url.searchParams.set("destination_place_id", pub.id);
    }
    return url.href;
}

export function createPubDiscovery({ retry, status, count, attribution, list, onResults, onSelect }) {
    let coordinates = null;
    let liveCoordinates = null;
    let lastSuccessfulLocation = null;
    let lastAttemptAt = -Infinity;
    let scheduledSearch = null;
    let mode = "location";
    let lastSuccessfulArea = null;
    let lastAreaAttemptAt = -Infinity;
    let areaTimer = null;
    let areaCandidate = null;
    let pending = null;
    let online = navigator.onLine;
    let interruptedSearch = null;
    let failedSearch = null;
    let cooldownUntil = 0;
    let retryTimer = null;
    let selectedButton = null;
    const buttons = new Map();

    function selectPub(id) {
        selectedButton?.setAttribute("aria-pressed", "false");
        selectedButton = buttons.get(id) ?? null;
        selectedButton?.setAttribute("aria-pressed", "true");
    }

    function renderResults(pubs, fitMap = true) {
        selectedButton = null;
        buttons.clear();

        const cards = pubs.map((pub) => {
            const card = document.createElement("li");
            card.className = "pub-card";
            const heading = document.createElement("h3");
            const select = document.createElement("button");
            select.type = "button";
            select.className = "pub-card-select";
            const icon = document.createElement("span");
            icon.className = "pub-card-icon";
            icon.textContent = "🍺";
            icon.setAttribute("aria-hidden", "true");
            select.textContent = pub.name || "Unnamed pub";
            select.setAttribute("aria-pressed", "false");
            select.addEventListener("click", () => onSelect(pub.id));
            buttons.set(pub.id, select);
            heading.append(select);

            const address = document.createElement("p");
            address.className = "pub-card-address";
            address.textContent = pub.address || "Address unavailable";
            const directions = document.createElement("a");
            directions.href = directionsUrl(pub);
            directions.target = "_blank";
            directions.rel = "noopener noreferrer";
            directions.textContent = "Get directions";
            const navigationIcon = document.createElement("span");
            navigationIcon.className = "directions-icon";
            navigationIcon.setAttribute("aria-hidden", "true");
            directions.append(navigationIcon);

            card.append(icon, heading, address, directions);
            return card;
        });

        list.replaceChildren(...cards);
        attribution.hidden = pubs.length === 0;
        count.textContent = pubs.length === maxSearchResults
            ? `${pubs.length} pubs · maximum shown`
            : `${pubs.length} ${pubs.length === 1 ? "pub" : "pubs"}`;
        onResults(pubs, fitMap);
    }

    function updateLoading() {
        list.setAttribute("aria-busy", String(pending !== null));
    }

    retry.disabled = !online;

    function coolingDown() {
        return performance.now() < cooldownUntil;
    }

    function updateRetryAvailability() {
        clearTimeout(retryTimer);
        const remaining = cooldownUntil - performance.now();
        retry.disabled = !online || remaining > 0;
        if (remaining > 0) {
            retryTimer = setTimeout(updateRetryAvailability, Math.min(Math.ceil(remaining), 2_147_483_647));
        }
    }

    function clearFeedback() {
        failedSearch = null;
        retry.hidden = true;
        status.textContent = "";
    }

    function showFailure(request, message, cooldownMs) {
        failedSearch = request;
        retry.hidden = false;
        status.textContent = message;
        if (cooldownMs) {
            cooldownUntil = performance.now() + cooldownMs;
            cancelMapMovement();
            updateRetryAvailability();
        }
    }

    function refreshAfterMovement() {
        clearTimeout(scheduledSearch);
        scheduledSearch = null;
        if (!online || coolingDown() || mode !== "location" || pending || !liveCoordinates || !lastSuccessfulLocation
            || liveCoordinates.accuracy > maximumLiveAccuracyMeters
            || haversineDistance(lastSuccessfulLocation, liveCoordinates) < minimumMovementMeters) {
            return;
        }

        const remaining = automaticSearchIntervalMs - (performance.now() - lastAttemptAt);
        if (remaining > 0) {
            scheduledSearch = setTimeout(refreshAfterMovement, Math.ceil(remaining));
        } else {
            search("automatic");
        }
    }

    function cancelMapMovement() {
        clearTimeout(areaTimer);
        areaTimer = null;
        areaCandidate = null;
    }

    function abortPending() {
        pending?.controller.abort();
        pending = null;
        updateLoading();
        clearFeedback();
    }

    function refreshMapArea() {
        clearTimeout(areaTimer);
        areaTimer = null;
        if (!online || coolingDown() || !areaCandidate || pending) {
            return;
        }
        const { center, origin, readyAt } = areaCandidate;
        if (haversineDistance(lastSuccessfulArea ?? origin, center) < minimumAreaMovementMeters) {
            cancelMapMovement();
            return;
        }
        const remaining = Math.max(readyAt, lastAreaAttemptAt + areaSearchIntervalMs) - performance.now();
        if (remaining > 0) {
            areaTimer = setTimeout(refreshMapArea, Math.ceil(remaining));
            return;
        }
        cancelMapMovement();
        search("area", center, origin);
    }

    function moveMap(center, origin) {
        if (interruptedSearch?.source === "area") {
            interruptedSearch = null;
        }
        if (pending?.source === "area"
            && haversineDistance(pending.coordinates, center) >= minimumAreaMovementMeters) {
            abortPending();
        }
        if (haversineDistance(lastSuccessfulArea ?? origin, center) < minimumAreaMovementMeters) {
            cancelMapMovement();
            return;
        }
        mode = "area";
        if (coolingDown()) {
            failedSearch = { source: "area", coordinates: center, areaOrigin: origin };
            return;
        }
        if (failedSearch) {
            clearFeedback();
        }
        clearTimeout(scheduledSearch);
        scheduledSearch = null;
        if (pending && pending.source !== "area") {
            abortPending();
        }
        areaCandidate = { center, origin, readyAt: performance.now() + areaDebounceMs };
        refreshMapArea();
    }

    function restoreLocation() {
        const wasExploring = mode === "area";
        mode = "location";
        cancelMapMovement();
        if (pending?.source === "area") {
            abortPending();
        }
        if (wasExploring) {
            if (coolingDown()) {
                failedSearch = { source: "recenter" };
                return;
            }
            clearFeedback();
            search("recenter");
        }
    }

    async function search(source, searchCenter = coordinates, areaOrigin) {
        if (!searchCenter || coolingDown()) {
            return;
        }

        if (pending) {
            return;
        }
        if (!online) {
            interruptedSearch = { source, coordinates: searchCenter, areaOrigin };
            return;
        }
        const controller = new AbortController();
        const request = { controller, coordinates: searchCenter, source, areaOrigin };
        pending = request;
        const isArea = source === "area";
        const fitMap = source === "initial";
        if (isArea) {
            lastAreaAttemptAt = performance.now();
        } else {
            lastAttemptAt = performance.now();
        }
        clearTimeout(scheduledSearch);
        scheduledSearch = null;
        clearFeedback();
        updateLoading();
        status.textContent = "Finding pubs…";
        const timeout = setTimeout(() => {
            controller.abort(new DOMException("Search timed out", "TimeoutError"));
        }, 12000);

        try {
            const response = await searchNearby(request.coordinates, searchRadiusMeters, controller.signal);
            if (pending !== request) {
                return;
            }
            controller.signal.throwIfAborted();
            if (response.error) {
                showFailure(request, response.error, response.cooldownMs);
                return;
            }
            const { pubs } = response;
            renderResults(pubs, fitMap);
            if (pending !== request) {
                return;
            }
            if (isArea) {
                lastSuccessfulArea = request.coordinates;
            } else {
                lastSuccessfulLocation = request.coordinates;
            }
            status.textContent = pubs.length === 0 ? "No pubs found here." : "";
        } catch {
            if (pending === request) {
                showFailure(request, searchFailureMessage(controller.signal));
            }
        } finally {
            clearTimeout(timeout);
            if (pending === request) {
                pending = null;
                updateLoading();
                if (mode === "area") {
                    refreshMapArea();
                } else if (liveCoordinates !== request.coordinates) {
                    refreshAfterMovement();
                }
            }
        }
    }

    retry.addEventListener("click", () => {
        if (!failedSearch || pending || coolingDown()) {
            return;
        }
        const { source, coordinates: failedCenter, areaOrigin } = failedSearch;
        cancelMapMovement();
        search(source, source === "area" ? failedCenter : coordinates, areaOrigin);
    });

    return {
        selectPub,
        moveMap,
        cancelMapMovement,
        restoreLocation,
        isExploringArea: () => mode === "area",
        setOnline(value) {
            if (online === value) {
                return;
            }
            online = value;
            updateRetryAvailability();
            if (!online) {
                if (pending) {
                    interruptedSearch = pending;
                    abortPending();
                }
                refreshMapArea();
                refreshAfterMovement();
                return;
            }

            const interrupted = interruptedSearch;
            interruptedSearch = null;
            if (mode === "area") {
                if (!areaCandidate && interrupted?.source === "area") {
                    areaCandidate = {
                        center: interrupted.coordinates,
                        origin: interrupted.areaOrigin,
                        readyAt: performance.now(),
                    };
                }
                refreshMapArea();
            } else if (interrupted && interrupted.source !== "area" && interrupted.source !== "automatic") {
                search(interrupted.source);
            } else {
                refreshAfterMovement();
            }
        },
        setLocation(location) {
            coordinates = location;
            if (mode === "location") {
                search("initial");
            }
        },
        locationUnavailable(hasMap) {
            if (mode === "location" && !pending && !count.textContent) {
                status.textContent = hasMap
                    ? "Move the map to find pubs."
                    : "Allow location access to find pubs near you.";
            }
        },
        updateLiveLocation(location) {
            coordinates = location;
            liveCoordinates = location;
            refreshAfterMovement();
        },
        pauseLiveUpdates() {
            liveCoordinates = null;
            clearTimeout(scheduledSearch);
            scheduledSearch = null;
        },
    };
}
