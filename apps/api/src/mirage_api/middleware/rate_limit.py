"""Per-client rate limiting (spec section 49, Phase 14 deliverable).

A fixed-window counter keyed by client IP, in-process (no Redis/external
store) — appropriate for a single-operator console backed by SQLite, not a
public multi-tenant API. `/api/v1/health` is exempt so monitoring/liveness
checks are never throttled. The limit is a constructor argument (read from
`MirageSettings.mirage_rate_limit_per_minute` by `mirage_api.main.
create_app`), not a module-level constant, so tests can build an app with a
deliberately tiny limit without needing to patch global state.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from mirage_api.errors import ErrorEnvelope

_WINDOW_SECONDS = 60.0
_EXEMPT_PATHS = frozenset({"/api/v1/health"})


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, requests_per_minute: int) -> None:  # noqa: ANN001 - starlette app type
        super().__init__(app)
        self._limit = requests_per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.url.path in _EXEMPT_PATHS or self._limit <= 0:
            return await call_next(request)

        client_key = request.client.host if request.client else "unknown"
        now = time.monotonic()
        window = self._hits[client_key]
        while window and now - window[0] > _WINDOW_SECONDS:
            window.popleft()

        if len(window) >= self._limit:
            retry_after = max(1, int(_WINDOW_SECONDS - (now - window[0])))
            envelope = ErrorEnvelope(
                error_code="RATE_LIMITED",
                message=f"Rate limit of {self._limit} requests/minute exceeded.",
                request_id=getattr(request.state, "request_id", None),
            )
            return JSONResponse(
                status_code=429,
                content=envelope.model_dump(),
                headers={"Retry-After": str(retry_after)},
            )

        window.append(now)
        return await call_next(request)
