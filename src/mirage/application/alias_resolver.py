"""Action alias resolution (spec section 17).

Aliases live in versioned JSON config (`src/mirage/config/action_aliases.json`),
not scattered across code. This is deliberately a small, bounded,
deterministic phrase-matching table — spec section 16 explicitly forbids a
"giant keyword engine"; freeform understanding is the model's job. This
resolver exists only as the deterministic fallback/normalization role
section 16 does allow, used by `mirage.application.planner_service` to fill
in a plan step's `action_class` when the model didn't supply one.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from mirage.domain.enums import ActionClass

DEFAULT_ALIASES_PATH = Path(__file__).resolve().parents[1] / "config" / "action_aliases.json"


@dataclass(frozen=True)
class ActionAliasEntry:
    canonical_action: ActionClass
    aliases: tuple[str, ...]


class AliasResolver:
    def __init__(self, entries: list[ActionAliasEntry]) -> None:
        self._entries = entries

    def resolve_action_class(self, text: str) -> ActionClass | None:
        lowered = text.strip().lower()
        for entry in self._entries:
            for alias in entry.aliases:
                if alias.strip().lower() in lowered:
                    return entry.canonical_action
        return None

    @classmethod
    def from_json_file(cls, path: Path = DEFAULT_ALIASES_PATH) -> AliasResolver:
        data = json.loads(path.read_text(encoding="utf-8"))
        entries = [
            ActionAliasEntry(
                canonical_action=ActionClass(item["canonical_action"]),
                aliases=tuple(item["aliases"]),
            )
            for item in data["actions"]
        ]
        return cls(entries)
