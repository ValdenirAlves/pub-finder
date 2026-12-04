"""Run the mocked frontend regressions in a local Chromium browser."""

import argparse
import re
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from urllib.parse import urlsplit

from fastapi.testclient import TestClient

from app import main
from app.core.settings import Settings

TEST_DIR = Path(__file__).resolve().parent
ASSETS = {
    f"/static/{asset.name}": asset for asset in (main.APP_DIR / "static").iterdir()
    if asset.suffix in {".js", ".css"}
}
ASSETS.update({
    "/mock.js": TEST_DIR / "browser_mocks.js",
    "/check.js": TEST_DIR / "browser_scenarios.js",
})


class FixtureHandler(BaseHTTPRequestHandler):
    homepage: bytes

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/":
            content, media_type = self.homepage, "text/html"
        elif path in ASSETS:
            asset = ASSETS[path]
            content = asset.read_bytes()
            media_type = "text/css" if asset.suffix == ".css" else "text/javascript"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", f"{media_type}; charset=utf-8")
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, format: str, *args: object) -> None:
        pass


def run(browser: Path) -> None:
    settings = Settings(
        _env_file=None,
        google_maps_api_key="test-browser-key",
        google_maps_map_id="DEMO_MAP_ID",
        google_places_api_key="",
    )
    with ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler) as server:
        origin = f"http://127.0.0.1:{server.server_port}"
        client = TestClient(main.app, base_url=origin)
        with patch.object(main, "settings", settings):
            homepage = client.get("/").text
        FixtureHandler.homepage = (
            homepage.replace("</head>", '<script src="/mock.js"></script></head>')
            .replace("</body>", '<script type="module" src="/check.js"></script></body>')
            .encode()
        )

        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            for scenario, size in (("mobile", "390,850"), ("desktop", "1100,850"), ("denied", "390,850")):
                with TemporaryDirectory(prefix="pubfinder-browser-", ignore_cleanup_errors=True) as profile:
                    result = subprocess.run(
                        [
                            str(browser), "--headless=new", "--disable-gpu",
                            "--disable-background-networking", "--no-first-run",
                            f"--user-data-dir={profile}", f"--window-size={size}",
                            "--virtual-time-budget=5000", "--dump-dom", f"{origin}/?{scenario}",
                        ],
                        capture_output=True, encoding="utf-8", errors="replace", timeout=30, check=True,
                    )
                match = re.search(r'data-test-result="([^"]*)"', result.stdout)
                outcome = match[1] if match else "No result reported by the browser"
                if outcome != "PASS":
                    raise AssertionError(f"{scenario}: {outcome}")
                print(f"{scenario}: passed")
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("browser", type=Path, help="Path to Chrome or Edge")
    run(parser.parse_args().browser)
