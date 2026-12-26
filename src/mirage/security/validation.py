"""Input guardrails (spec section 42): Unicode normalization and maximum
message length, applied before any freeform text reaches a model prompt.

Prompt-injection-shaped text is deliberately *not* stripped or rewritten
here — spec section 42 says such markers are "treated as data," meaning the
interpreter always embeds the normalized message as data inside a fixed
instruction template (see `mirage.application.interpreter_service`), never
concatenates it as raw instructions. Stripping it would be both unnecessary
and would risk destroying legitimate user content.
"""

from __future__ import annotations

import unicodedata


class InputValidationError(Exception):
    pass


DEFAULT_MAX_MESSAGE_LENGTH = 8000


def normalize_user_message(text: str, max_length: int = DEFAULT_MAX_MESSAGE_LENGTH) -> str:
    normalized = unicodedata.normalize("NFC", text).strip()
    if not normalized:
        raise InputValidationError("message is empty after normalization")
    if len(normalized) > max_length:
        raise InputValidationError(
            f"message exceeds maximum length of {max_length} characters (got {len(normalized)})"
        )
    return normalized
