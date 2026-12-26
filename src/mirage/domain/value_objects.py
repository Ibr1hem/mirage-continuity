"""Small shared value objects and helpers used across domain entities."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from enum import Enum
from typing import NewType

from mirage.domain.errors import InvalidStateTransitionError


def new_id() -> str:
    """Generate a UUID4 string identifier (spec section 11: every table uses
    UUID strings)."""
    return str(uuid.uuid4())


# Produced by mirage.continuity.state_hasher / mirage.execution.effect_identity
# (Phase 05/08). The domain layer only carries these as opaque strings.
Sha256Digest = NewType("Sha256Digest", str)

# "<EFFECT_TYPE>:<hex>", e.g. "SEND_EMAIL:9f1ab..." (spec section 23.4).
EffectFingerprint = NewType("EffectFingerprint", str)


def guard_transition[EnumT: Enum](
    entity: str,
    current: EnumT,
    target: EnumT,
    allowed: Mapping[EnumT, frozenset[EnumT]],
) -> None:
    """Raise InvalidStateTransitionError unless `target` is reachable from
    `current` per the `allowed` transition map. Shared by every stateful
    domain entity's state machine."""
    if target not in allowed.get(current, frozenset()):
        raise InvalidStateTransitionError(entity, current, target)
