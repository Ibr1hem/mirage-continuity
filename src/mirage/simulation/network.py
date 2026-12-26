"""Simulated network connectivity (spec sections 15, 26). A controllable
flag, not real network state — deterministic and test/experiment-driven,
matching `FailureMode.DISCONNECT_BEFORE_TOOL`/`DISCONNECT_DURING_TOOL`/
`DISCONNECT_AFTER_TOOL`.
"""

from __future__ import annotations


class SimulatedConnectivity:
    def __init__(self, connected: bool = True) -> None:
        self._connected = connected

    def is_connected(self) -> bool:
        return self._connected

    def disconnect(self) -> None:
        self._connected = False

    def reconnect(self) -> None:
        self._connected = True
