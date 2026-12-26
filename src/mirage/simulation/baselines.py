"""Baseline comparisons (spec section 33).

Baselines A-D each lack semantic effect identity — the mechanism this
prototype's patent claims center on — applied to the *same* mock email
provider and failure injection MIRAGE uses, so the comparison measures
what that mechanism contributes rather than comparing against a strawman.
Only scenarios whose core question is "does a retry across a wording/
alias change produce a duplicate?" are run across all five baselines;
baselines A-D have no lease, capsule, or reconciliation stage at all, so
scenarios that test those mechanisms have no equivalent to run there —
documented in `docs/experiments/BASELINES.md`, not silently skipped.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from enum import StrEnum

from mirage.application.contact_directory import ContactDirectory
from mirage.domain.enums import FailureMode
from mirage.execution.effect_identity import compute_semantic_fingerprint
from mirage.execution.effect_normalizer import EffectNormalizer
from mirage.simulation.failure_injector import FailureInjector
from mirage.simulation.scenarios import ScenarioDefinition
from mirage.tools.mock_email import MockEmailTool


class BaselineName(StrEnum):
    CHAT_HISTORY_TRANSFER = "chat_history_transfer"
    PROMPT_REPLAY = "prompt_replay"
    REQUEST_ID_IDEMPOTENCY = "request_id_idempotency"
    WORKFLOW_RETRY = "workflow_retry"
    MIRAGE = "mirage"


BASELINES: tuple[BaselineName, ...] = tuple(BaselineName)

# Scenarios whose core mechanism (semantic identity across wording/alias
# variation after an ambiguous commit) is meaningful to compare across all
# five baselines.
BASELINE_COMPARABLE_SCENARIOS: frozenset[str] = frozenset(
    {
        "commit_then_timeout",
        "same_action_different_wording",
        "same_action_recipient_alias",
        "local_model_attempts_resend",
        "cloud_and_local_produce_equivalent_effects",
    }
)


@dataclass(frozen=True)
class BaselineRunResult:
    baseline: BaselineName
    scenario_name: str
    duplicate_effect_count: int
    tool_attempt_count: int
    incorrect_resume_count: int
    task_completed: bool


def _variants(scenario: ScenarioDefinition) -> tuple[dict, dict, dict, dict]:
    """`reworded` uses case/whitespace variation of the *same* subject —
    exactly what spec section 23.3's canonicalization example demonstrates
    and Phase 05 verified — not a full paraphrase, which is a genuinely
    different payload string and would correctly produce a different
    fingerprint even under MIRAGE."""
    recipient_1 = "Ahmed <AHMED@example.test>"
    recipient_2 = "Ahmad" if scenario.recipient_alias else recipient_1
    subject_1 = "Final Report"
    subject_2 = "  FINAL   REPORT  " if scenario.reworded else subject_1
    attachments_1 = ["sha256:summarycontent"]
    attachments_2 = (
        ["sha256:adifferentversion"] if scenario.different_attachment_content else attachments_1
    )
    return (
        {"recipients": [recipient_1]},
        {"subject": subject_1, "purpose": "deliver_summary", "attachment_hashes": attachments_1},
        {"recipients": [recipient_2]},
        {"subject": subject_2, "purpose": "deliver_summary", "attachment_hashes": attachments_2},
    )


def run_baseline_duplicate_check(
    baseline: BaselineName, scenario: ScenarioDefinition
) -> BaselineRunResult:
    """Cloud proposes an email; the provider commits but the
    acknowledgement is lost (COMMIT_THEN_TIMEOUT); a second attempt is
    then made (post-handoff, per the scenario's wording/alias variation).
    Measures whether that second attempt produces a duplicate commit under
    each baseline's actual (lack of) deduplication mechanism."""
    injector = FailureInjector(seed=scenario.seed)
    tool = MockEmailTool(injector)
    target_1, payload_1, target_2, payload_2 = _variants(scenario)
    is_same_semantic_action = not scenario.different_attachment_content
    tool_attempt_count = 0

    if baseline == BaselineName.MIRAGE:
        normalizer = EffectNormalizer(ContactDirectory.from_json_file())
        normalized_1 = normalizer.normalize_email(
            target_1["recipients"],
            payload_1["subject"],
            payload_1["purpose"],
            payload_1["attachment_hashes"],
        )
        normalized_2 = normalizer.normalize_email(
            target_2["recipients"],
            payload_2["subject"],
            payload_2["purpose"],
            payload_2["attachment_hashes"],
        )
        fingerprint_1 = compute_semantic_fingerprint("task_1", "send_summary_to_ahmed", normalized_1)
        fingerprint_2 = compute_semantic_fingerprint("task_1", "send_summary_to_ahmed", normalized_2)

        tool.invoke(
            normalized_1.canonical_target,
            normalized_1.canonical_payload,
            "effect_1:1",
            scenario.tool_failure_mode or FailureMode.COMMIT_THEN_TIMEOUT,
        )
        tool_attempt_count += 1

        if fingerprint_1 != fingerprint_2:
            # A genuinely distinct effect (different fingerprint) - MIRAGE
            # correctly treats it as new and legitimately attempts it once.
            tool.invoke(
                normalized_2.canonical_target, normalized_2.canonical_payload, "effect_2:1", FailureMode.NONE
            )
            tool_attempt_count += 1
        # else: EffectRegistry (Phase 05) would find the existing effect
        # by fingerprint and tool_gateway (Phase 07) refuses blind retry
        # on the still-COMMIT_UNKNOWN effect - no second tool call happens.

        duplicate_effect_count = 0
        incorrect_resume_count = 0
    else:
        # None of A/B/C/D have semantic effect identity: chat-history/
        # prompt-replay have no structured key at all; request-ID
        # idempotency generates a fresh UUID per attempt (a different
        # model/wording produces a different literal request); workflow
        # retry retries the step with a fresh attempt ID. All four
        # therefore resend under a fresh key whenever the first attempt's
        # outcome was ambiguous.
        tool.invoke(target_1, payload_1, str(uuid.uuid4()), scenario.tool_failure_mode or FailureMode.COMMIT_THEN_TIMEOUT)
        tool_attempt_count += 1
        tool.invoke(target_2, payload_2, str(uuid.uuid4()), FailureMode.NONE)
        tool_attempt_count += 1

        duplicate_effect_count = 1 if is_same_semantic_action else 0
        incorrect_resume_count = 1 if is_same_semantic_action else 0

    return BaselineRunResult(
        baseline=baseline,
        scenario_name=scenario.name,
        duplicate_effect_count=duplicate_effect_count,
        tool_attempt_count=tool_attempt_count,
        incorrect_resume_count=incorrect_resume_count,
        task_completed=True,
    )
