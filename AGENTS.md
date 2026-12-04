# PubFinder Ireland — Project Instructions

## Project overview

A mobile-first web application that automatically discovers nearby pubs using browser geolocation, Google Maps and Google Places API.

## Technology stack

- Python 3.13
- uv
- FastAPI
- Uvicorn
- Pydantic
- Pydantic Settings
- HTTPX
- Jinja2
- HTML5
- CSS
- Vanilla JavaScript
- Pytest

## MVP requirements

- Automatic user geolocation.
- Google Maps integration.
- Nearby pub discovery.
- Custom map markers.
- Fixed 5 km search radius in the frontend.
- Distance calculation.
- Filter by opening status.
- Sort by distance or rating.
- Automatic search updates based on user movement.
- Google Maps directions.
- Mobile-first responsive interface.
- PWA support.
- Deployment to Render.

## Python environment and dependency management

- Use Python 3.13.
- Use uv as the exclusive dependency and environment manager.
- Manage dependencies through pyproject.toml.
- Maintain uv.lock for reproducible installations.
- Use `uv add` for production dependencies.
- Use `uv add --dev` for development dependencies.
- Use `uv sync` to synchronize dependencies.
- Use `uv run` to execute Python commands.
- Do not use pip directly.
- Do not generate requirements.txt unless explicitly required for deployment.
- Include pyproject.toml, uv.lock and .python-version in version control.
- Exclude .venv from version control.

## Architecture guidelines

- Keep the architecture simple.
- Use `app/main.py` for application setup, middleware, lifespan management, and
  router registration. Keep the homepage and health routes there.
- Put shared application settings and logging configuration in `app/core/`.
- Put API route handlers and their dependency injection in `app/routers/`.
- Put public Pydantic request and response models in `app/schemas/`. Keep
  provider-specific response models with the service that consumes them.
- Put external integrations and related application logic in `app/services/`.
- Put pure, reusable functions in `app/utils/`.
- Keep Jinja2 templates in `app/templates/` and browser assets in `app/static/`.
- Keep the UI map-first, with a compact results list and only essential
  user-facing feedback. Keep location accuracy, distance references, and
  search timing internal.
- Keep map-area discovery always on and start live GPS tracking automatically
  when permission allows. Use the fixed 5 km radius for all frontend searches
  while preserving the backend API's radius parameter.
- Preserve the approved compact header, map-first mobile layout, desktop
  sidebar, card styling, map markers and controls. Keep PWA installation
  and offline indicators discreet.
- Keep PWA routes in `app/routers/pwa.py`, the manifest and worker in
  `app/pwa/`, and browser registration in `app/static/pwa.js`.
- Precache only explicitly allowlisted public styles, scripts, icons and
  the offline page. Bump the PubFinder cache version when these assets
  change, and remove only obsolete PubFinder caches. Keep dynamic pages
  network-first and exclude API requests, credentials, locations, Google
  results, third-party resources and non-GET requests from the cache.
- Use absolute `app.*` imports and add `__init__.py` to Python packages. Routers
  may depend on services and schemas. Services must not import routers or
  `app/main.py`.
- Follow separation of concerns and SOLID principles where appropriate.
- Use Python type hints.
- Use asynchronous HTTP requests for external APIs.
- Validate API inputs with Pydantic.
- Store secrets in environment variables.
- Never expose the server-side Google Places API key.
- Restrict the browser-side Google Maps API key.
- Avoid unnecessary dependencies and abstractions.
- Do not introduce React, Node.js, databases, authentication, Docker or AI during the MVP.

## Development workflow

- Implement one milestone at a time.
- Do not implement future milestones without explicit instructions.
- Explain important Python and FastAPI concepts.
- Write clean, readable and maintainable code.
- Use English for source code, comments, documentation and UI.
- Provide explanations to the developer in Portuguese.
- Add automated tests where appropriate.
- Run tests after each implementation using uv run pytest.
- Report modified files, test results and outstanding issues.
- Do not commit or push changes without explicit approval.

## Learning objectives

The developer is experienced with Node.js, TypeScript and NestJS and is learning Python and FastAPI.

When relevant, explain Python and FastAPI concepts by comparing them with equivalent NestJS and TypeScript concepts.

Prioritize practical learning without unnecessary theoretical complexity.

The MVP should be achievable within one or two working days.
