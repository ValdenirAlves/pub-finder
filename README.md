# PubFinder Ireland

Find your next pint. PubFinder Ireland requests your browser location, searches
for nearby pubs, and displays the results on a Google map and in a list ordered
by distance. Every search from the homepage uses a fixed 5 km radius.

With location permission, the homepage searches at the first valid GPS fix
and starts live tracking. It can search again after at least 200 m of movement
from the last successful GPS search, with accuracy of 100 m or better and at
least 60 seconds since the last GPS search attempt. Tracking pauses when the
tab is hidden.

Panning the map also discovers pubs, including when you deny location
permission. Map-area searches use the settled map center, wait 1.5 seconds,
require at least 300 m of displacement and space automatic attempts at least
5 seconds apart. GPS still updates the blue marker during area exploration.
Use the floating location control to return to GPS-based discovery.

## Project structure

```text
app/
  main.py                 Application setup, lifespan, homepage, and health check
  core/
    settings.py           Environment configuration
    access_logging.py     Access log query-string filtering
  routers/
    pubs.py               Nearby search route and dependency injection
  schemas/
    pub.py                Public search and response models
  services/
    google_places.py      Places API integration and provider response mapping
  utils/
    distance.py           Haversine distance calculation
  templates/              Jinja2 templates
  static/                 CSS and browser JavaScript
  pwa/                    Web App Manifest and root-scoped service worker
tests/                    Route tests, mocked provider calls, and browser simulations
```

FastAPI manages the HTTP client through its application lifespan. The pubs
router validates queries and delegates Google requests to the Places service.
The map-first interface uses a Jinja2 template and vanilla JavaScript modules
for geolocation, map rendering and search coordination.

## Local setup

Use Python 3.13 and uv. From the project root, sync the locked dependencies if you
are setting up a fresh checkout.

```sh
uv sync --locked
```

Copy `.env.example` to `.env` and fill in the values below. Keep the populated
`.env` local. Both Google integrations can be configured independently.

## Configure Google Maps

1. In Google Cloud, enable the **Maps JavaScript API** in a project with billing
   configured. Create a browser API key and restrict it to the **Maps JavaScript
   API** and the websites that will serve the app. For local testing, add the
   referrer you use, such as `http://127.0.0.1:8000/*`.
2. Use `.env.example` as a reference to create or update the project-root
   `.env`. Set `GOOGLE_MAPS_API_KEY` to the restricted browser key. The key
   is visible to browsers by design. Keep server-side keys separate.
3. Set `GOOGLE_MAPS_MAP_ID` to your JavaScript Map ID. Leave it empty to use
   Google's `DEMO_MAP_ID` during development. Restart the server after changing
   configuration.

Process environment variables take precedence over `.env`. The homepage,
geolocation, and health check also work with an empty Maps API key.

See [Google Maps setup and key restrictions](https://developers.google.com/maps/documentation/javascript/get-api-key).

## Configure Places API (New)

Set `GOOGLE_PLACES_API_KEY` in the process environment or the project-root
`.env` and restart the server. Use a separate server-side key restricted to
**Places API (New)**. The server sends it to Google as a request header.
Without that key, the nearby endpoint returns HTTP 503. The homepage and health
check remain available.

## Run locally

```sh
uv run uvicorn app.main:app --reload --no-proxy-headers
```

Open [the homepage](http://127.0.0.1:8000/). The
[health endpoint](http://127.0.0.1:8000/health) returns HTTP 200 and
`{"status": "ok"}`.

## Test the map-first experience

1. Open the homepage with both Google keys configured and grant location
   access. In DevTools **Network**, filter for `/api/pubs/nearby`. Confirm
   that the initial search runs once with `radius=5000`. Verify that the
   map comes first on a narrow screen and that the list sits beside it on
   desktop.
2. In Chrome DevTools **Sensors**, use `53.3500, -6.2600` for the initial
   location. Change the latitude to `53.3505` and check that the blue marker
   moves without a new search. Then use `53.3530` and verify that a GPS search
   can start once 60 seconds have elapsed, if accuracy is 100 m or better.
   Switch tabs and return to check that live tracking resumes.
3. Pan the map by at least 300 m. Confirm that a search starts after 1.5
   seconds and that automatic area attempts stay at least 5 seconds apart.
   The blue GPS marker remains independent of the map center. Repeat with
   location permission denied to verify that panning still works.
4. Select a pub name or beer marker to check map and list synchronization.
   Click the floating location icon to return to GPS-based discovery.
   Confirm that these controls leave Google Maps attribution visible.
   Check **Get directions** opens the correct place in a new tab.
5. In DevTools, block `/api/pubs/nearby` and pan to a new area. Existing
   results should stay visible. Unblock the request and select **Retry
   search**. Pan to a remote area to check the empty state. A full list
   of 20 results indicates that the maximum is shown.

### Test the API directly

Open [Swagger UI](http://127.0.0.1:8000/docs) and use **Try it out** on
`GET /api/pubs/nearby`, or run this command with sample coordinates in Dublin.

```powershell
Invoke-RestMethod 'http://127.0.0.1:8000/api/pubs/nearby?lat=53.35&lng=-6.26&radius=2000'
```

`lat` is required and ranges from -90 to 90. `lng` is required and ranges from
-180 to 180. `radius` is optional and accepts integer metres from 500 to 5000,
with a default of 2000.

Check that `count` matches the length of `pubs` and that distances are
nondecreasing. Distances are measured along the Earth's surface using the
Haversine formula. Missing names, addresses, or primary types are returned as
`null`. An empty result has `count: 0` and `pubs: []`. Try `lat=91` to verify
HTTP 422 without making an upstream request. Temporarily remove the key and
restart to verify HTTP 503 with a valid query.

The endpoint returns HTTP 429 with `Retry-After` when local search limits
are reached. It returns HTTP 502 for provider rejection, connectivity problems, or
an invalid provider response, HTTP 503 for missing configuration or upstream
rate limits, and HTTP 504 for timeouts. Manual requests with a configured key
can consume Google API quota. Automated tests use HTTPX mock transports.

## Privacy and limitations

- The browser requests permission for GPS. To search, it sends the chosen GPS
  position or map center and radius to FastAPI as query parameters. FastAPI
  forwards the search center and radius to Google Places. The browser also
  connects directly to Google to render the map.
- The app keeps the latest position and search results in page memory. It uses
  no database, local storage or cookies to persist them. Uvicorn access logs
  omit client IP addresses and query strings. Hosting infrastructure can
  keep its own logs. See the [Privacy Policy](http://127.0.0.1:8000/privacy)
  when the app is running.
- Results depend on Google Places coverage and are limited to 20 per search.
  Ordering uses straight-line distance. The app has no opening-hours or
  ratings filters.
- The Maps browser key is visible to users of the page and requires website
  and API restrictions. The separate Places key stays on the server. Manual
  searches with live credentials can consume Google quota.

## Install the app

Open the site over HTTPS. For local testing on the same device, use
`http://localhost:8000/` or `http://127.0.0.1:8000/`. A plain HTTP LAN
address is insufficient for service workers and geolocation on a phone.

- **Android:** In Chrome, select **Install app** when offered, or use the
  browser menu's **Add to Home screen** or **Install app** entry.
- **iOS:** In Safari, tap **Share**, then **Add to Home Screen**. Enable
  **Open as Web App** when Safari offers the option. Launch from the Home
  Screen to open in standalone mode.
- **Desktop:** In Chrome or Edge, use **Install app** in the header when
  available, or look for the installation option in the address bar or
  browser menu. Browser support and install eligibility can vary.

## PWA architecture and offline behaviour

`/manifest.webmanifest` defines the app identity, scope, standalone display,
theme and icons. `app/static/pwa.js` handles optional installation UI and
registers `/service-worker.js` for the whole site. The service worker
precaches a versioned allowlist of public CSS, JavaScript, icons and the
static offline page. Activation removes obsolete PubFinder caches. An update
normally waits for existing tabs and app windows to close before activating.
Increment the cache version whenever a precached asset changes.

Navigations try the network first and show the offline page if the request
fails. Dynamic HTML, API responses, Google assets, user coordinates and pub
results are excluded from the application cache. An already open page can
keep showing the list in memory while offline. Discovery pauses, and an
interrupted or queued search can resume when connectivity returns. A fresh
offline launch needs one prior successful online visit so the worker and
fallback are in place. Offline maps and offline pub discovery are unavailable.

### Test or troubleshoot the PWA

1. In Chrome DevTools, open **Application** and inspect **Manifest** for icon
   and installability diagnostics. Under **Service Workers**, check the
   worker is activated and controls the root scope. Reload once if needed.
2. Inspect **Cache Storage**. The PubFinder cache should contain only the
   allowlisted public assets. While the app is open, switch DevTools to
   **Offline**, pan the map, and confirm the offline indicator and lack of
   new searches. Reload to see the offline fallback, then go online and
   select **Try again**.
3. During development, use **Update on reload** or **Update** under **Service
   Workers** to check for changes. For a clean test, unregister the worker
   and clear **Cache Storage** for this origin, then reload online. Clearing
   all site data may also reset site preferences.

## Prepare a Render deployment

Use Render's native Python runtime and the tracked `.python-version` (3.13).
If setting `PYTHON_VERSION` in Render, use a full supported 3.13 patch version.
Use these commands for the subsequent deployment:

```sh
# Build
uv sync --locked --no-dev

# Start
uv run --no-sync uvicorn app.main:app --host 0.0.0.0 --port "$PORT" --workers 1 --no-proxy-headers
```

Render supplies `PORT`. Set the HTTP health check path to `/health`.
Use HTTPS on the public site so that geolocation and the service worker work.
See [Render Python versions](https://render.com/docs/python-version),
[Web Services](https://render.com/docs/web-services) and
[health checks](https://render.com/docs/health-checks).

| Variable | Production value |
|---|---|
| `APP_ENV` | `production` disables Swagger, ReDoc and OpenAPI. |
| `RATE_LIMIT_ENABLED` | `true` |
| `RATE_LIMIT_PER_IP_PER_MINUTE` | `12` by default |
| `RATE_LIMIT_GLOBAL_PER_DAY` | `100` by default |
| `RATE_LIMIT_GLOBAL_PER_MONTH` | `3000` by default |
| `TRUSTED_HOSTS` | JSON array of exact public hostnames. Include the host Render uses for its health check, normally the service subdomain or a verified custom domain. |
| `TRUSTED_PROXY_IPS` | JSON array of verified direct proxy IPs or CIDRs. Keep `[]` until the ingress trust boundary is verified. |
| `GOOGLE_MAPS_API_KEY` | Browser key restricted to the approved HTTPS origins and Maps JavaScript API. |
| `GOOGLE_MAPS_MAP_ID` | Production JavaScript Map ID. |
| `GOOGLE_PLACES_API_KEY` | Server secret restricted to Places API (New) and the outbound IPs Google sees. |

### Proxy and quota limits

Keep Uvicorn's `--no-proxy-headers` flag so the application sees the actual
socket peer. PubFinder only considers `X-Forwarded-For` from configured
proxy addresses and picks the first untrusted IP from the right. Leave the
allowlist empty until the direct Render peer addresses and header behaviour
are verified for the service, including an incoming spoofed header. The
public documentation did not establish that trust boundary. With an empty
allowlist, clients behind a shared proxy share its per-IP bucket. Global
limits still apply. Render's outbound ranges are for egress to Google.

The limiter reserves an attempt before each Google request, including requests
that later fail. Per-IP counters use fixed minute windows. Global counters use
UTC days and calendar months. An exhausted limit returns `429` with
`Retry-After`. The counters live in one process, reset on restart and are
independent across workers and instances. Use a single Uvicorn worker and one
instance for the intended MVP limits. They do not guarantee a financial cap.
Render Free instances can sleep after 15 minutes without traffic, cold-start
on the next request, restart and have monthly usage limits. Use them for
testing or previews. See [Render Free limitations](https://render.com/docs/free).

### Verification before public launch

- Check HTTPS, `/health`, permitted hosts, the map and PWA installation.
  Confirm `/docs`, `/redoc` and `/openapi.json` return 404 on production.
- Confirm ingress proxy identities and test that client-supplied forwarding
  headers cannot change the client bucket. Check the hosting provider's own
  URL and IP logging separately.
- Restrict the Places key to the service's verified egress IPs (shared regional
  ranges or dedicated egress as appropriate). Apply Google API quotas and
  billing alerts to the Maps and Places usage. Billing alerts notify you
  about spending. See [Render egress](https://render.com/docs/outbound-ip-addresses),
  [Google key restrictions](https://developers.google.com/maps/api-security-best-practices)
  and [Google Maps cost controls](https://developers.google.com/maps/billing-and-pricing/manage-costs).
- Supply the actual publisher/operator identity and privacy contact, review
  hosting disclosures, and publish the application's Terms of Use incorporating
  Google's terms. Keep Google Maps attribution visible on the map and the list.
  Review attribution for results shown without a map, including logo guidance,
  any applicable provider credits, and the terms for the billing region.
  See [Google Places policies and attribution](https://developers.google.com/maps/documentation/places/web-service/policies).
- To verify a local limit without Google charges, run the mocked rate-limit
  and browser tests below. Check that the first requests succeed, the next
  returns `429` with `Retry-After`, and the page retains its results.

## Run tests

```sh
uv run pytest -v
```

Run the frontend simulations with an installed Chrome or Edge browser. The
test fixture replaces geolocation, the Maps script and nearby requests.

```powershell
uv run python -m tests.browser_simulation 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
```

Starlette still accepts the installed HTTPX client for `TestClient` and emits
a deprecation warning. The app keeps HTTPX for Google Places. Review
`httpx2` as a development-only TestClient dependency in a separate dependency
update, and rerun the HTTP and browser suites before changing the lockfile.
See [Starlette TestClient](https://starlette.dev/testclient/).
