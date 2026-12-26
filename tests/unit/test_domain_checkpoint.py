from datetime import UTC, datetime

from mirage.domain.checkpoint import Checkpoint

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def test_checkpoint_create_and_round_trip() -> None:
    checkpoint = Checkpoint.create(
        task_id="task_1",
        branch_id="branch_cloud",
        sequence=1,
        plan_version=1,
        state_hash="sha256:deadbeef",
        now=NOW,
        completed_step_ids=("step_1", "step_2"),
        active_step_id="step_3",
        verified_facts=("report_v2 exists",),
        uncertain_effect_ids=("effect_1",),
    )
    assert checkpoint.sequence == 1
    assert checkpoint.uncertain_effect_ids == ("effect_1",)
    dumped = checkpoint.model_dump_json()
    assert Checkpoint.model_validate_json(dumped) == checkpoint
