"""Connectivity port (spec section 15 routing, section 26 DISCONNECT_*
modes). Pure interface — `mirage.simulation.network` provides the
controllable test/experiment implementation.
"""

from __future__ import annotations

from typing import Protocol


class ConnectivityChecker(Protocol):
    def is_connected(self) -> bool: ...
