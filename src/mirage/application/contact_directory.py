"""Fixture contact resolution (spec sections 19, 49 Phase 04).

A deterministic lookup, not a model guess: `InterpreterService` always
resolves PERSON entities against this directory and overrides whatever the
model claimed (invariant 19, spec section 3 — deterministic rules override
model suggestions for safety-critical decisions; recipient resolution for
an eventual `SEND_EXTERNAL_MESSAGE` effect is exactly that kind of decision).
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel

DEFAULT_CONTACT_DIRECTORY_PATH = (
    Path(__file__).resolve().parents[3] / "fixtures" / "documents" / "contact_directory.json"
)


class ContactRecord(BaseModel):
    id: str
    name: str
    email: str
    aliases: tuple[str, ...] = ()


class ContactDirectory:
    def __init__(self, records: list[ContactRecord]) -> None:
        self._by_key: dict[str, ContactRecord] = {}
        for record in records:
            self._by_key[record.name.strip().lower()] = record
            for alias in record.aliases:
                self._by_key[alias.strip().lower()] = record

    def resolve(self, name: str) -> ContactRecord | None:
        return self._by_key.get(name.strip().lower())

    @classmethod
    def from_json_file(cls, path: Path = DEFAULT_CONTACT_DIRECTORY_PATH) -> ContactDirectory:
        data = json.loads(path.read_text(encoding="utf-8"))
        records = [ContactRecord.model_validate(item) for item in data]
        return cls(records)

    @classmethod
    def empty(cls) -> ContactDirectory:
        return cls([])
