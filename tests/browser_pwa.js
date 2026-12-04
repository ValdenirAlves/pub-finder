async function checkPwa() {
    const require = (condition, label) => {
        if (!condition) throw Error(label);
    };
    const install = document.getElementById("install-app");
    let prompts = 0;
    const offerInstall = () => {
        const event = new Event("beforeinstallprompt", { cancelable: true });
        event.prompt = async () => {
            prompts += 1;
            return { outcome: "dismissed" };
        };
        window.dispatchEvent(event);
    };
    require(install.hidden, "install action initially hidden");
    installMedia.matches = true;
    installMedia.dispatchEvent(new Event("change"));
    offerInstall();
    require(install.hidden, "standalone hides install action");
    installMedia.matches = false;
    installMedia.dispatchEvent(new Event("change"));
    require(!install.hidden, "browser prompt enables install action");
    install.click();
    await tick();
    offerInstall();
    require(install.hidden && prompts === 1, "dismissed prompt is not repeated");

    document.body.dataset.testStage = "worker registration";
    const registration = await navigator.serviceWorker.ready;
    require(registration.scope === location.origin + "/", "root worker scope");
    require(registration.active.scriptURL.endsWith("/service-worker.js"), "registered production worker");
    for (let attempt = 0; attempt < 20 && !navigator.serviceWorker.controller; attempt += 1) {
        await tick();
    }
    require(navigator.serviceWorker.controller, "active worker controls page");
    document.body.dataset.testStage = "worker cache";
    const keys = await caches.keys();
    require(keys.includes("other-app-test") && !keys.includes("pubfinder-obsolete"), "selective cache cleanup");
    const appCaches = keys.filter((key) => key.startsWith("pubfinder-"));
    require(appCaches.length === 1, "one active app cache");
    const cache = await caches.open(appCaches[0]);
    const paths = (await cache.keys()).map((request) => new URL(request.url).pathname).sort();
    const expected = [
        "/static/styles.css", "/static/home.js", "/static/geolocation.js", "/static/maps.js",
        "/static/distance.js", "/static/pub-search.js", "/static/pubs.js", "/static/pwa.js",
        "/static/icons/icon-192.png", "/static/icons/icon-512.png", "/static/icons/icon-maskable-512.png",
        "/static/icons/apple-touch-icon.png", "/static/offline.html",
    ].sort();
    require(JSON.stringify(paths) === JSON.stringify(expected), "cache only holds explicit static assets");

    document.body.dataset.testStage = "worker exclusions";
    require((await browserFetch("/api/cache-probe?lat=1&lng=2")).ok, "API request reaches test server");
    const external = `http://localhost:${location.port}/third-party-probe`;
    require((await browserFetch(external)).ok, "cross-origin fixture reaches test server");
    require((await browserFetch("/static/styles.css", { method: "POST" })).status === 501,
        "non-GET request bypasses worker");
    require((await browserFetch("/")).ok, "homepage remains available from network");
    require(!(await cache.match("/")) && !(await cache.match("/api/cache-probe?lat=1&lng=2"))
        && !(await cache.match(external)), "homepage, API and external data excluded");

    document.body.dataset.testStage = "offline navigation";
    const frame = document.createElement("iframe");
    const loaded = new Promise((resolve) => frame.addEventListener("load", resolve, { once: true }));
    frame.src = "/navigation-failure";
    document.body.append(frame);
    await loaded;
    require(frame.contentDocument?.querySelector("h2")?.textContent === "You're offline", "offline navigation fallback");
    frame.remove();
}
