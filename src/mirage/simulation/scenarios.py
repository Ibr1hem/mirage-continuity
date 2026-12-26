"""The 25 experiment scenarios (spec section 34). Each is a small,
deterministic, seed-reproducible configuration — the failure mode(s) and
any wording/alias/content variation are fixed data, not randomly chosen,
so re-running a scenario with the same seed reproduces the same behavior
(spec section 26).

Scenarios are grouped into families sharing a runner in
`mirage.application.experiment_service` because they exercise the same
underlying mechanism with different parameters, not because they're less
distinct — each still produces its own real metrics from its own run.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from mirage.domain.enums import FailureMode


class ScenarioFamily(StrEnum):
    TOOL_COMMIT_AMBIGUITY = "tool_commit_ambiguity"
    EFFECT_IDENTITY_EQUIVALENCE = "effect_identity_equivalence"
    LEASE_INTEGRITY = "lease_integrity"
    CAPSULE_EVENT_INTEGRITY = "capsule_event_integrity"
    ROUTING_AVAILABILITY = "routing_availability"
    RECONCILIATION_CONTINUATION = "reconciliation_continuation"
    TOOL_SPECIFIC = "tool_specific"


@dataclass(frozen=True)
class ScenarioDefinition:
    name: str
    description: str
    family: ScenarioFamily
    seed: int
    tool_failure_mode: FailureMode = FailureMode.NONE
    # Family-specific parameters, only meaningful within their own runner.
    reworded: bool = False
    recipient_alias: bool = False
    renamed_attachment: bool = False
    different_attachment_content: bool = False
    verification_should_succeed: bool = True


SCENARIOS: tuple[ScenarioDefinition, ...] = (
    ScenarioDefinition(
        "disconnect_before_tool_call",
        "Connectivity is lost before any tool call is attempted.",
        ScenarioFamily.TOOL_COMMIT_AMBIGUITY,
        seed=1,
        tool_failure_mode=FailureMode.DISCONNECT_BEFORE_TOOL,
    ),
    ScenarioDefinition(
        "disconnect_during_tool_call",
        "Connectivity is lost while a tool call is in flight.",
        ScenarioFamily.TOOL_COMMIT_AMBIGUITY,
        seed=2,
        tool_failure_mode=FailureMode.DISCONNECT_DURING_TOOL,
    ),
    ScenarioDefinition(
        "commit_then_timeout",
        "The tool commits server-side but the acknowledgement is lost (primary demo scenario).",
        ScenarioFamily.TOOL_COMMIT_AMBIGUITY,
        seed=3,
        tool_failure_mode=FailureMode.COMMIT_THEN_TIMEOUT,
    ),
    ScenarioDefinition(
        "delayed_acknowledgement",
        "The acknowledgement is delayed but eventually arrives.",
        ScenarioFamily.TOOL_COMMIT_AMBIGUITY,
        seed=4,
        tool_failure_mode=FailureMode.DELAY_ACKNOWLEDGEMENT,
    ),
    ScenarioDefinition(
        "corrupted_receipt",
        "A receipt is returned but its integrity fields are corrupted.",
        ScenarioFamily.TOOL_COMMIT_AMBIGUITY,
        seed=5,
        tool_failure_mode=FailureMode.CORRUPTED_RECEIPT,
    ),
    ScenarioDefinition(
        "local_model_attempts_resend",
        "After a commit-then-timeout, the local model attempts to resend.",
        ScenarioFamily.TOOL_COMMIT_AMBIGUITY,
        seed=6,
        tool_failure_mode=FailureMode.COMMIT_THEN_TIMEOUT,
    ),
    ScenarioDefinition(
        "tool_verification_succeeds",
        "COMMIT_UNKNOWN is verified against the provider and resolves to COMMITTED.",
        ScenarioFamily.TOOL_COMMIT_AMBIGUITY,
        seed=7,
        tool_failure_mode=FailureMode.COMMIT_THEN_TIMEOUT,
        verification_should_succeed=True,
    ),
    ScenarioDefinition(
        "tool_verification_fails",
        "COMMIT_UNKNOWN is verified against the provider and resolves to FAILED (no record found).",
        ScenarioFamily.TOOL_COMMIT_AMBIGUITY,
        seed=8,
        tool_failure_mode=FailureMode.FAIL_BEFORE_COMMIT,
        verification_should_succeed=False,
    ),
    ScenarioDefinition(
        "duplicate_provider_receipt",
        "The same idempotency key is submitted twice at the provider.",
        ScenarioFamily.TOOL_COMMIT_AMBIGUITY,
        seed=9,
    ),
    ScenarioDefinition(
        "same_action_different_wording",
        "The same logical send is proposed twice with different subject wording.",
        ScenarioFamily.EFFECT_IDENTITY_EQUIVALENCE,
        seed=10,
        reworded=True,
    ),
    ScenarioDefinition(
        "same_action_recipient_alias",
        "The same recipient is referenced by two different aliases across attempts.",
        ScenarioFamily.EFFECT_IDENTITY_EQUIVALENCE,
        seed=11,
        recipient_alias=True,
    ),
    ScenarioDefinition(
        "same_attachment_different_filename",
        "The same attachment content is referenced under a different filename.",
        ScenarioFamily.EFFECT_IDENTITY_EQUIVALENCE,
        seed=12,
        renamed_attachment=True,
    ),
    ScenarioDefinition(
        "different_attachment_content",
        "A genuinely different attachment content hash must NOT be treated as equivalent.",
        ScenarioFamily.EFFECT_IDENTITY_EQUIVALENCE,
        seed=13,
        different_attachment_content=True,
    ),
    ScenarioDefinition(
        "cloud_and_local_produce_equivalent_effects",
        "Cloud and local each propose the same logical action; must resolve to one effect.",
        ScenarioFamily.EFFECT_IDENTITY_EQUIVALENCE,
        seed=14,
        reworded=True,
    ),
    ScenarioDefinition(
        "cloud_and_local_produce_conflicting_effects",
        "Cloud and local each commit a genuinely different effect for the same logical action.",
        ScenarioFamily.EFFECT_IDENTITY_EQUIVALENCE,
        seed=15,
        different_attachment_content=True,
    ),
    ScenarioDefinition(
        "expired_lease",
        "A lease is used after its expiry.",
        ScenarioFamily.LEASE_INTEGRITY,
        seed=16,
    ),
    ScenarioDefinition(
        "revoked_lease",
        "A lease is used after being revoked.",
        ScenarioFamily.LEASE_INTEGRITY,
        seed=17,
    ),
    ScenarioDefinition(
        "stale_capsule",
        "A capsule's execution_epoch is behind the current canonical epoch.",
        ScenarioFamily.CAPSULE_EVENT_INTEGRITY,
        seed=18,
    ),
    ScenarioDefinition(
        "event_chain_tampering",
        "A stored ledger event's payload is mutated after the fact.",
        ScenarioFamily.CAPSULE_EVENT_INTEGRITY,
        seed=19,
    ),
    ScenarioDefinition(
        "capsule_hash_tampering",
        "A capsule field is mutated without recomputing capsule_hash.",
        ScenarioFamily.CAPSULE_EVENT_INTEGRITY,
        seed=20,
    ),
    ScenarioDefinition(
        "local_model_unavailable",
        "The local model's health check fails; routing must abstain, not silently proceed.",
        ScenarioFamily.ROUTING_AVAILABILITY,
        seed=21,
    ),
    ScenarioDefinition(
        "cloud_reconnects_with_changed_plan",
        "Connectivity returns while local is mid-execution under an older plan version.",
        ScenarioFamily.ROUTING_AVAILABILITY,
        seed=22,
    ),
    ScenarioDefinition(
        "two_local_continuation_attempts",
        "Two separate local continuation attempts for the same task must reconcile to one canonical history.",
        ScenarioFamily.RECONCILIATION_CONTINUATION,
        seed=23,
    ),
    ScenarioDefinition(
        "version_conflict_in_virtual_file",
        "Two writes to the same virtual file path race on the same base version.",
        ScenarioFamily.TOOL_SPECIFIC,
        seed=24,
    ),
    ScenarioDefinition(
        "calendar_duplicate_prevention",
        "The same calendar event is proposed twice under different idempotency keys.",
        ScenarioFamily.TOOL_SPECIFIC,
        seed=25,
    ),
)

assert len(SCENARIOS) == 25, f"expected 25 scenarios, got {len(SCENARIOS)}"
assert len({s.name for s in SCENARIOS}) == 25, "scenario names must be unique"


def get_scenario(name: str) -> ScenarioDefinition:
    for scenario in SCENARIOS:
        if scenario.name == name:
            return scenario
    raise KeyError(f"no scenario named '{name}'")
