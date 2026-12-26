"""Deterministic failure injection (spec section 26).

The failure *mode* itself is always an explicit, directly-specified
argument to a tool call — never randomly chosen — so "every scenario must
be reproducible with a seed" only has to cover synthetic provider ID
generation (message IDs, event IDs). Given the same seed, the same
sequence of `next_id` calls always produces the same IDs, which is what
makes a whole scenario run byte-for-byte reproducible.
"""

from __future__ import annotations

import random


class FailureInjector:
    def __init__(self, seed: int) -> None:
        self.seed = seed
        self._rng = random.Random(seed)

    def next_id(self, prefix: str) -> str:
        return f"{prefix}_{self._rng.getrandbits(64):016x}"
