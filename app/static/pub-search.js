const rateLimitDetail = "Nearby pub search is temporarily rate-limited.";
const timeoutMessage = "The search took too long. Please try again.";
const unavailableMessage = "Pub search is temporarily unavailable. Please try again later.";
const rateLimitMessage = "Too many searches right now. Please wait a moment and try again.";
const unexpectedMessage = "Something went wrong while searching for pubs. Please try again.";
const defaultCooldownMs = 60_000;

function retryDelay(response) {
    const header = response.headers.get("Retry-After")?.trim();
    const delay = header && /^\d+$/.test(header)
        ? Number(header) * 1000
        : Date.parse(header ?? "") - Date.now();
    return Number.isSafeInteger(delay) ? Math.max(1000, delay) : defaultCooldownMs;
}

export async function searchNearby({ latitude, longitude }, radius, signal) {
    const params = new URLSearchParams({ lat: latitude, lng: longitude, radius });
    let response;
    try {
        response = await fetch(`/api/pubs/nearby?${params}`, { signal, cache: "no-store" });
    } catch (error) {
        if (signal.aborted) {
            throw error;
        }
        return { error: unavailableMessage };
    }

    switch (response.status) {
        case 429:
            return { error: rateLimitMessage, cooldownMs: retryDelay(response) };
        case 504:
            return { error: timeoutMessage };
        case 503: {
            const body = await response.json().catch(() => null);
            return body?.detail === rateLimitDetail
                ? { error: rateLimitMessage, cooldownMs: retryDelay(response) }
                : { error: unavailableMessage };
        }
        case 502:
            return { error: unavailableMessage };
        default:
            if (!response.ok) {
                return { error: unexpectedMessage };
            }
    }

    const body = await response.json();
    if (!Array.isArray(body?.pubs)) {
        throw new Error("Invalid nearby search response.");
    }
    return { pubs: body.pubs };
}

export function searchFailureMessage(signal) {
    if (signal.reason?.name === "TimeoutError") {
        return timeoutMessage;
    }
    return unexpectedMessage;
}
