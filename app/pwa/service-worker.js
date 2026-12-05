const cachePrefix = "pubfinder-";
const cacheName = `${cachePrefix}v2`;
const offlinePage = "/static/offline.html";
const assets = [
    "/static/styles.css",
    "/static/home.js",
    "/static/geolocation.js",
    "/static/maps.js",
    "/static/distance.js",
    "/static/pub-search.js",
    "/static/pubs.js",
    "/static/pwa.js",
    "/static/icons/icon-192.png",
    "/static/icons/icon-512.png",
    "/static/icons/icon-maskable-512.png",
    "/static/icons/apple-touch-icon.png",
    offlinePage,
];
const allowedUrls = new Set(assets.map((path) => new URL(path, self.location.origin).href));

self.addEventListener("install", (event) => {
    const requests = assets.map((path) => new Request(path, {
        cache: "reload",
        credentials: "omit",
        redirect: "error",
    }));
    event.waitUntil(caches.open(cacheName).then((cache) => cache.addAll(requests)));
});

self.addEventListener("activate", (event) => {
    event.waitUntil((async () => {
        const keys = await caches.keys();
        await Promise.all(keys
            .filter((key) => key.startsWith(cachePrefix) && key !== cacheName)
            .map((key) => caches.delete(key)));
        await self.clients.claim();
    })());
});

self.addEventListener("fetch", (event) => {
    const { request } = event;
    const url = new URL(request.url);
    if (request.method !== "GET" || url.origin !== self.location.origin
        || url.pathname === "/api" || url.pathname.startsWith("/api/")) {
        return;
    }

    if (request.mode === "navigate") {
        event.respondWith(fetch(request, { cache: "no-store" }).catch(async () => {
            const cache = await caches.open(cacheName);
            return (await cache.match(offlinePage)) ?? Response.error();
        }));
    } else if (allowedUrls.has(url.href)) {
        event.respondWith((async () => {
            const cache = await caches.open(cacheName);
            return (await cache.match(request)) ?? fetch(request);
        })());
    }
});
