"""Effect normalization (spec sections 23.1–23.3).

Produces the `target`/`payload` structures that feed
`mirage.execution.effect_identity.compute_semantic_fingerprint`. Recipient
normalization reuses `ContactDirectory` (Phase 04) so that "Ahmed",
"Ahmad", and "أحمد" all resolve to the same canonical email — the same
deterministic-override principle used during interpretation (invariant 19)
applies here to effect identity.

Only the fields spec section 23.1 calls "canonicalization inputs" that are
genuinely structural (recipients/targets, semantic payload, artifact
content hashes) are accepted here. Volatile values (section 23.2 — attempt
timestamps, request UUIDs, model wording, provider response times,
branch-local event IDs, random nonces) have no parameter to accept them
through in the first place, so they cannot leak into a fingerprint by
accident.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parseaddr
from typing import Any

from mirage.application.contact_directory import ContactDirectory
from mirage.domain.enums import EffectType


@dataclass(frozen=True)
class NormalizedEffect:
    effect_type: EffectType
    canonical_target: dict[str, Any]
    canonical_payload: dict[str, Any]


def _normalize_text(value: str) -> str:
    """Collapse internal whitespace, trim, lowercase (spec section 23.3:
    " Final Report " -> "final report"). For freeform prose (subject,
    title) — not for tag-like fields, see `_normalize_slug`."""
    return " ".join(value.split()).lower()


def _normalize_slug(value: str) -> str:
    """`purpose` is a semantic tag (spec section 23.3 example:
    "deliver_summary"), not freeform prose — "Deliver Summary" and
    "deliver_summary" must normalize identically, so whitespace and
    underscores are both collapsed to a single underscore before
    lowercasing."""
    return "_".join(value.replace("_", " ").split()).lower()


def _normalize_path(value: str) -> str:
    return value.strip().replace("\\", "/").lower()


class EffectNormalizer:
    def __init__(self, contacts: ContactDirectory) -> None:
        self._contacts = contacts

    def normalize_recipient(self, raw: str) -> str:
        """Extract-and-lowercase an embedded email address if present
        ("Ahmed <AHMED@example.test>" -> "ahmed@example.test", via
        `email.utils.parseaddr` — RFC 2822 address parsing, not a
        substring search, so it never silently swallows a leading
        character that happens to fall outside a hand-rolled regex's
        charset); otherwise resolve as a contact alias; otherwise fall
        back to a lowercased, trimmed literal (still deterministic, just
        unresolved)."""
        _, address = parseaddr(raw)
        if "@" in address:
            return address.strip().lower()
        contact = self._contacts.resolve(raw.strip())
        if contact is not None:
            return contact.email.lower()
        return raw.strip().lower()

    def normalize_email(
        self,
        recipients: Sequence[str],
        subject: str,
        purpose: str,
        attachment_hashes: Sequence[str] = (),
    ) -> NormalizedEffect:
        normalized_recipients = sorted({self.normalize_recipient(r) for r in recipients})
        canonical_target = {"recipients": normalized_recipients}
        canonical_payload = {
            "subject": _normalize_text(subject),
            "purpose": _normalize_slug(purpose),
            "attachment_hashes": sorted(attachment_hashes),
        }
        return NormalizedEffect(EffectType.SEND_EMAIL, canonical_target, canonical_payload)

    def normalize_create_file(self, path: str, content_hash: str, purpose: str) -> NormalizedEffect:
        return NormalizedEffect(
            EffectType.CREATE_FILE,
            {"path": _normalize_path(path)},
            {"content_hash": content_hash, "purpose": _normalize_slug(purpose)},
        )

    def normalize_update_file(self, path: str, content_hash: str, purpose: str) -> NormalizedEffect:
        return NormalizedEffect(
            EffectType.UPDATE_FILE,
            {"path": _normalize_path(path)},
            {"content_hash": content_hash, "purpose": _normalize_slug(purpose)},
        )

    def normalize_calendar_event(
        self,
        attendees: Sequence[str],
        start_time: datetime,
        title: str,
        purpose: str,
    ) -> NormalizedEffect:
        normalized_attendees = sorted({self.normalize_recipient(a) for a in attendees})
        canonical_target = {
            "attendees": normalized_attendees,
            "start_time": start_time.astimezone(UTC).isoformat(),
        }
        canonical_payload = {"title": _normalize_text(title), "purpose": _normalize_slug(purpose)}
        return NormalizedEffect(EffectType.CREATE_CALENDAR_EVENT, canonical_target, canonical_payload)
