"""Canonical semantic effect identity (spec section 23).

This is one of the five invention components (see
`docs/invention/INVENTION_NUCLEUS.md`, #4). `compute_semantic_fingerprint`
implements the identity algorithm (spec section 23.4, steps 5-9: artifact
substitution and volatile-value removal already happened in
`effect_normalizer` by construction, so only serialize/hash/prefix remain
here) over the canonicalization inputs from spec section 23.1 — with one
deliberate, documented exception.

**Deviation from a literal reading of section 23.1**: `checkpoint_hash` and
`execution_epoch` are *not* folded into the hash, even though section 23.1
lists them as "canonicalization inputs." Section 23.1 is read here as "data
the `CanonicalEffect` record carries," not "data the identity hash is
computed over" — because hashing them would break the exact guarantee the
primary demonstration scenario requires (spec section 5): the cloud branch
proposes a send at epoch 1 under one checkpoint; after handoff, local and
then reconnection must recognize *the same* logical effect at a new epoch
and/or checkpoint. If epoch/checkpoint were part of the hash, the local
branch's reference to "the same" send would compute to a *different*
fingerprint than the cloud's original attempt, the duplicate lookup would
miss, and `duplicate_effects` could never be provably zero across a
handoff — the opposite of what this component exists to guarantee. Both
values are still recorded on `CanonicalEffect.checkpoint_hash`/
`execution_epoch` for audit purposes; they just don't participate in
equivalence.

Hashed instead: `task_id`, `logical_action_id`, `effect_type`, and the
normalized `target`/`payload` — exactly what spec section 23.5's
equivalence/non-equivalence rules require and nothing else.
"""

from __future__ import annotations

from mirage.execution.effect_normalizer import NormalizedEffect
from mirage.security.integrity import canonical_json_dumps, sha256_hex


def compute_semantic_fingerprint(
    task_id: str,
    logical_action_id: str,
    normalized: NormalizedEffect,
) -> str:
    canonical_input = {
        "task_id": task_id,
        "logical_action_id": logical_action_id,
        "effect_type": normalized.effect_type.value,
        "target": normalized.canonical_target,
        "payload": normalized.canonical_payload,
    }
    digest = sha256_hex(canonical_json_dumps(canonical_input))
    return f"{normalized.effect_type.value}:{digest}"
