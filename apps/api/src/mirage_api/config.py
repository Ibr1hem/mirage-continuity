"""API-layer configuration. Thin wrapper around the shared settings loader."""

from __future__ import annotations

from mirage.config.settings import MirageSettings, get_settings

__all__ = ["MirageSettings", "get_settings"]
