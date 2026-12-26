from datetime import UTC, datetime

from mirage.continuity.checkpoint_builder import build_checkpoint
from mirage.continuity.state_hasher import compute_state_hash
from mirage.domain.checkpoint import Checkpoint

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def test_build_checkpoint_state_hash_matches_independent_computation() -> None:
    checkpoint = build_checkpoint(
        task_id="task_1",
        branch_id="branch_1",
        sequence=1,
        plan_version=1,
        now=NOW,
        completed_step_ids=("step_1",),
        active_step_id="step_2",
        uncertain_effect_ids=("effect_1",),
    )
    expected = compute_state_hash(
        task_id="task_1",
        branch_id="branch_1",
        sequence=1,
        plan_version=1,
        completed_step_ids=("step_1",),
        active_step_id="step_2",
        verified_facts=(),
        assumptions=(),
        pending_actions=(),
        uncertain_effect_ids=("effect_1",),
    )
    assert checkpoint.state_hash == expected


def test_build_checkpoint_round_trip_serialization() -> None:
    checkpoint = build_checkpoint(
        task_id="task_1", branch_id="branch_1", sequence=2, plan_version=1, now=NOW
    )
    dumped = checkpoint.model_dump_json()
    assert Checkpoint.model_validate_json(dumped) == checkpoint


def test_different_calls_with_same_content_produce_same_hash_different_ids() -> None:
    first = build_checkpoint(task_id="task_1", branch_id="branch_1", sequence=1, plan_version=1, now=NOW)
    second = build_checkpoint(task_id="task_1", branch_id="branch_1", sequence=1, plan_version=1, now=NOW)
    assert first.state_hash == second.state_hash
    assert first.id != second.id
