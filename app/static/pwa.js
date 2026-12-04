const installButton = document.querySelector("#install-app");
const iosHelp = document.querySelector("#ios-install");
const offlineStatus = document.querySelector("#offline-status");
const standalone = window.matchMedia("(display-mode: standalone)");
const iosDevice = /iPhone|iPad|iPod/.test(navigator.userAgent)
    || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
let installPrompt = null;
let promptUsed = false;
let installed = false;

function updateInstallActions() {
    const appMode = installed || standalone.matches || navigator.standalone === true;
    installButton.hidden = appMode || !installPrompt || promptUsed;
    iosHelp.hidden = appMode || !iosDevice || !installButton.hidden;
}

window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    installPrompt = event;
    updateInstallActions();
});

installButton.addEventListener("click", async () => {
    if (!installPrompt || promptUsed) {
        return;
    }
    const prompt = installPrompt;
    installPrompt = null;
    promptUsed = true;
    updateInstallActions();
    try {
        await prompt.prompt();
    } catch {
        // The browser menu still provides installation when available.
    }
});

window.addEventListener("appinstalled", () => {
    installed = true;
    installPrompt = null;
    updateInstallActions();
});
standalone.addEventListener("change", updateInstallActions);
updateInstallActions();

function updateConnectivity() {
    offlineStatus.textContent = navigator.onLine ? "" : "Offline";
}

window.addEventListener("online", updateConnectivity);
window.addEventListener("offline", updateConnectivity);
updateConnectivity();

if (window.isSecureContext && "serviceWorker" in navigator) {
    navigator.serviceWorker.register("/service-worker.js", { scope: "/" }).catch(() => {
        // Discovery works without the service worker.
    });
}
