"""Redaction of secrets and sensitive fields from structured log events.

Per spec section 46: API keys and authorization headers must never appear in
logs, and full prompts are not logged by default.
"""

from __future__ import annotations

from typing import Any

_REDACTED = "[REDACTED]"

_SECRET_KEY_MARKERS = (
    "api_key",
    "apikey",
    "authorization",
    "auth_header",
    "secret",
    "token",
    "password",
)

_VERBOSE_KEYS = (
    "prompt",
    "raw_prompt",
    "chain_of_thought",
)


def redact_event(event_dict: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of ``event_dict`` with secret-shaped keys redacted.

    Verbose keys (full prompts, hidden reasoning) are dropped entirely rather
    than redacted in place, since they should not be logged by default at all.
    """
    redacted: dict[str, Any] = {}
    for key, value in event_dict.items():
        lowered = key.lower()
        if any(marker in lowered for marker in _SECRET_KEY_MARKERS):
            redacted[key] = _REDACTED
        elif any(marker in lowered for marker in _VERBOSE_KEYS):
            continue
        else:
            redacted[key] = value
    return redacted
