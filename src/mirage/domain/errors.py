"""Domain-level errors.

Invalid state transitions must raise one of these — never be silently
ignored or coerced (spec invariants, section 3; spec section 10: "Invalid
transitions must raise domain errors").
"""

from __future__ import annotations

from typing import Any


class MirageDomainError(Exception):
    """Base class for all domain-layer errors."""


class InvalidStateTransitionError(MirageDomainError):
    def __init__(self, entity: str, current: Any, target: Any) -> None:
        self.entity = entity
        self.current = current
        self.target = target
        super().__init__(f"{entity}: invalid transition {current!r} -> {target!r}")


class DomainValidationError(MirageDomainError):
    """Raised when domain-level structural validation fails
    (e.g. duplicate step IDs, dependency cycles) outside of Pydantic's own
    field validation."""
