const positionOptions = {
    enableHighAccuracy: true,
    timeout: 15000,
    maximumAge: 0,
};

const positionErrors = {
    1: "Location access was denied. Allow location in your browser's site settings and try again.",
    2: "Your location is unavailable. Check that location services are enabled and try again.",
    3: "Finding your location took too long. Please try again.",
};

function validCoordinates({ latitude, longitude, accuracy }) {
    if (![latitude, longitude, accuracy].every(Number.isFinite)
        || Math.abs(latitude) > 90 || Math.abs(longitude) > 180 || accuracy < 0) {
        return null;
    }
    return { latitude, longitude, accuracy };
}

export async function getCurrentLocation() {
    if (!window.isSecureContext) {
        return { error: "Location requires a secure connection. Open this site using HTTPS or localhost." };
    }

    if (typeof navigator.geolocation?.getCurrentPosition !== "function") {
        return { error: "This browser does not support geolocation. Try a different browser." };
    }

    return new Promise((resolve) => {
        navigator.geolocation.getCurrentPosition(
            ({ coords }) => {
                const coordinates = validCoordinates(coords);
                resolve(coordinates
                    ? { coordinates }
                    : { error: "Your location is unavailable. Please try again.", canRetry: true });
            },
            ({ code }) => {
                resolve({ error: positionErrors[code] ?? "We couldn't find your location. Please try again.", canRetry: true });
            },
            positionOptions,
        );
    });
}

export function createLocationTracking({ onPosition, onPause }) {
    let ready = false;
    let visible = false;
    let activeWatch = null;

    function stopWatch() {
        if (activeWatch) {
            const { id } = activeWatch;
            activeWatch = null;
            if (id !== undefined) {
                navigator.geolocation.clearWatch(id);
            }
        }
        onPause();
    }

    function syncWatch() {
        if (!ready || !visible) {
            stopWatch();
            return;
        }
        if (activeWatch) {
            return;
        }

        const geolocation = navigator.geolocation;
        if (typeof geolocation?.watchPosition !== "function"
            || typeof geolocation?.clearWatch !== "function") {
            return;
        }

        const watch = {};
        activeWatch = watch;
        try {
            watch.id = geolocation.watchPosition(
                ({ coords }) => {
                    if (activeWatch !== watch) {
                        return;
                    }
                    const coordinates = validCoordinates(coords);
                    if (!coordinates) {
                        onPause();
                        return;
                    }
                    onPosition(coordinates);
                },
                ({ code }) => {
                    if (activeWatch !== watch) {
                        return;
                    }
                    if (code === 1) {
                        stopWatch();
                        return;
                    }
                    onPause();
                },
                positionOptions,
            );
            if (activeWatch !== watch) {
                geolocation.clearWatch(watch.id);
            }
        } catch {
            activeWatch = null;
            onPause();
        }
    }

    return {
        setReady() {
            ready = true;
            syncWatch();
        },
        setVisible(value) {
            visible = value;
            syncWatch();
        },
    };
}
