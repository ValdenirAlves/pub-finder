const rateLimitDetail = "Nearby pub search is temporarily rate-limited.";
const timeoutMessage = "The search took too long. Please try again.";
const unavailableMessage = "Pub search is temporarily unavailable. Please try again later.";
const rateLimitMessage = "Too many searches right now. Please wait a moment and try again.";
const unexpectedMessage = "Something went wrong while searching for pubs. Please try again.";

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
            return { error: rateLimitMessage };
        case 504:
            return { error: timeoutMessage };
        case 503: {
            const body = await response.json().catch(() => null);
            return { error: body?.detail === rateLimitDetail ? rateLimitMessage : unavailableMessage };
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
