"""MIRAGE API entry point.

`create_app` is a factory (not just a module-level `app`) so tests can
build an app with dev routes force-enabled/disabled without depending on
process environment variables at import time — the module-level `app`
below (what `uvicorn mirage_api.main:app` serves) is just `create_app()`
called with real settings.
"""

from __future__ import annotations

from fastapi import FastAPI

from mirage_api.config import MirageSettings, get_settings
from mirage_api.errors import register_exception_handlers
from mirage_api.middleware import RateLimitMiddleware, RequestIDMiddleware
from mirage_api.routers import experiments, health, system, tasks


def create_app(settings: MirageSettings | None = None) -> FastAPI:
    resolved_settings = settings or get_settings()

    app = FastAPI(title="MIRAGE API", version="0.1.0")
    # Added in this order so RequestIDMiddleware ends up outermost (Starlette
    # wraps each `add_middleware` call around everything added before it) -
    # a request's id is set before rate limiting can reject it, so even a
    # 429 response carries a request_id.
    app.add_middleware(RateLimitMiddleware, requests_per_minute=resolved_settings.mirage_rate_limit_per_minute)
    app.add_middleware(RequestIDMiddleware)
    register_exception_handlers(app)

    # Every route depends on settings via `Depends(get_settings)`, not by
    # calling it directly - overriding the dependency here keeps route
    # handlers consistent with whatever settings object this app was built
    # from (important for tests, which build an app from an explicit
    # MirageSettings rather than one read from real process environment).
    app.dependency_overrides[get_settings] = lambda: resolved_settings

    app.include_router(health.router)
    app.include_router(system.router)
    app.include_router(tasks.router)
    app.include_router(experiments.router)

    if resolved_settings.mirage_dev_routes and resolved_settings.is_development:
        from mirage_api.routers import dev

        app.include_router(dev.router)

    return app


app = create_app()
