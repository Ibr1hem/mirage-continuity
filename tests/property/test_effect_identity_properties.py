"""Property tests for semantic effect identity (spec section 47):
- Equivalent semantic email actions produce the same effect identity.
- Different recipients produce different identities.
- Different attachment hashes produce different identities.
- Canonical JSON is deterministic.
"""

from __future__ import annotations

import random
import string

from hypothesis import given
from hypothesis import strategies as st

from mirage.application.contact_directory import ContactDirectory
from mirage.execution.effect_identity import compute_semantic_fingerprint
from mirage.execution.effect_normalizer import EffectNormalizer
from mirage.security.integrity import canonical_json_dumps

# Plain ASCII only: some Unicode letters (e.g. U+017F LATIN SMALL LETTER
# LONG S) don't round-trip through .upper()/.lower() to the same
# character, which would make this property fail for reasons unrelated to
# what it's actually testing (case-insensitive matching, not full Unicode
# case-folding equivalence, which spec section 23.4 doesn't ask for).
_ASCII_LETTERS = string.ascii_letters


def _normalizer() -> EffectNormalizer:
    return EffectNormalizer(ContactDirectory.from_json_file())


@given(
    subject=st.text(alphabet=_ASCII_LETTERS, min_size=1, max_size=15),
    leading_spaces=st.integers(min_value=0, max_value=3),
    trailing_spaces=st.integers(min_value=0, max_value=3),
)
def test_whitespace_and_case_variation_does_not_change_identity(
    subject: str, leading_spaces: int, trailing_spaces: int
) -> None:
    n = _normalizer()
    base = n.normalize_email(["ahmed@example.test"], subject, "deliver_summary")
    padded_upper_subject = (" " * leading_spaces) + subject.upper() + (" " * trailing_spaces)
    variant = n.normalize_email(["ahmed@example.test"], padded_upper_subject, "deliver_summary")

    fp_base = compute_semantic_fingerprint("task_1", "send_report", base)
    fp_variant = compute_semantic_fingerprint("task_1", "send_report", variant)
    assert fp_base == fp_variant


@given(recipient_a=st.emails(), recipient_b=st.emails())
def test_different_recipients_produce_different_identities(recipient_a: str, recipient_b: str) -> None:
    if recipient_a.lower() == recipient_b.lower():
        return
    n = _normalizer()
    fp_a = compute_semantic_fingerprint(
        "task_1", "send_report", n.normalize_email([recipient_a], "x", "p")
    )
    fp_b = compute_semantic_fingerprint(
        "task_1", "send_report", n.normalize_email([recipient_b], "x", "p")
    )
    assert fp_a != fp_b


@given(
    hash_a=st.text(alphabet="0123456789abcdef", min_size=6, max_size=12),
    hash_b=st.text(alphabet="0123456789abcdef", min_size=6, max_size=12),
)
def test_different_attachment_hashes_produce_different_identities(hash_a: str, hash_b: str) -> None:
    if hash_a == hash_b:
        return
    n = _normalizer()
    fp_a = compute_semantic_fingerprint(
        "task_1",
        "send_report",
        n.normalize_email(["ahmed@example.test"], "x", "p", attachment_hashes=[f"sha256:{hash_a}"]),
    )
    fp_b = compute_semantic_fingerprint(
        "task_1",
        "send_report",
        n.normalize_email(["ahmed@example.test"], "x", "p", attachment_hashes=[f"sha256:{hash_b}"]),
    )
    assert fp_a != fp_b


@given(st.dictionaries(st.text(alphabet="abcde", min_size=1, max_size=5), st.integers(), max_size=8))
def test_canonical_json_is_deterministic_regardless_of_key_insertion_order(d: dict[str, int]) -> None:
    shuffled_items = list(d.items())
    random.shuffle(shuffled_items)
    shuffled = dict(shuffled_items)
    assert canonical_json_dumps(d) == canonical_json_dumps(shuffled)
