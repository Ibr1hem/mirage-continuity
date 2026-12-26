"""Canonical JSON serialization and content hashing.

Shared low-level primitive used by the storage layer (canonical JSON text
columns, spec section 11) and by the event ledger's hash chaining (spec
section 18). Phase 05's semantic effect identity algorithm builds
domain-specific normalization (alias resolution, recipient sorting,
artifact-hash substitution) on top of `canonical_json_dumps`/`sha256_hex`,
but the effect fingerprint format itself (`<EFFECT_TYPE>:<hex>`) is
composed there, not here.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any


def canonical_json_dumps(value: Any) -> str:
    """Deterministic JSON serialization: sorted keys, compact separators,
    no ASCII escaping. Same logical value always produces the same bytes."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(data: bytes | str) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def content_hash(value: Any) -> str:
    """`sha256:<hex>` of the canonical JSON serialization of `value`."""
    return f"sha256:{sha256_hex(canonical_json_dumps(value))}"


def verify_content_hash(value: Any, expected: str) -> bool:
    return content_hash(value) == expected
