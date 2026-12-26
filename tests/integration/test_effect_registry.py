"""EffectRegistry: the duplicate-prevention mechanism itself (spec section
23, invariant 10). Uses the real SqlEffectRepository against a temporary
database (db_session fixture) rather than a fake, since duplicate
prevention across attempts is precisely a persistence-backed guarantee."""

from __future__ import annotations

from datetime import UTC, datetime

from mirage.application.contact_directory import ContactDirectory
from mirage.domain.task import Task
from mirage.execution.effect_normalizer import EffectNormalizer
from mirage.execution.effect_registry import EffectRegistry
from mirage.storage.repositories import SqlEffectRepository, SqlTaskRepository

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _normalizer() -> EffectNormalizer:
    return EffectNormalizer(ContactDirectory.from_json_file())


def _make_task(session, task_id: str = "task_1") -> None:
    task = Task.create("send report", "send report", NOW).model_copy(update={"id": task_id})
    SqlTaskRepository(session).save(task)


def test_register_or_get_creates_new_effect_on_first_proposal(db_session) -> None:
    _make_task(db_session)
    registry = EffectRegistry(SqlEffectRepository(db_session))
    normalized = _normalizer().normalize_email(
        ["ahmed@example.test"], "final report", "deliver_summary"
    )
    effect, created = registry.register_or_get(
        task_id="task_1",
        logical_action_id="send_summary_to_ahmed",
        normalized=normalized,
        execution_epoch=1,
        now=NOW,
    )
    assert created is True
    assert effect.semantic_fingerprint.startswith("SEND_EMAIL:")


def test_register_or_get_returns_existing_effect_for_equivalent_reworded_proposal(db_session) -> None:
    """This is the actual duplicate-prevention guarantee: a cloud attempt
    and a differently-worded local retry of the same logical action must
    resolve to one record, not two."""
    _make_task(db_session)
    registry = EffectRegistry(SqlEffectRepository(db_session))
    n = _normalizer()

    cloud_proposal = n.normalize_email(
        recipients=["Ahmed <AHMED@example.test>"], subject=" Final Report ", purpose="deliver_summary"
    )
    first, first_created = registry.register_or_get(
        task_id="task_1",
        logical_action_id="send_summary_to_ahmed",
        normalized=cloud_proposal,
        execution_epoch=1,
        now=NOW,
    )

    # Local branch, different epoch/checkpoint, reworded — same logical effect.
    local_proposal = n.normalize_email(
        recipients=["Ahmad"], subject="FINAL REPORT", purpose="Deliver Summary"
    )
    second, second_created = registry.register_or_get(
        task_id="task_1",
        logical_action_id="send_summary_to_ahmed",
        normalized=local_proposal,
        execution_epoch=2,
        now=NOW,
        checkpoint_hash="sha256:different_checkpoint",
    )

    assert first_created is True
    assert second_created is False
    assert second.id == first.id


def test_register_or_get_creates_distinct_effect_for_different_recipient(db_session) -> None:
    _make_task(db_session)
    registry = EffectRegistry(SqlEffectRepository(db_session))
    n = _normalizer()

    first, _ = registry.register_or_get(
        task_id="task_1",
        logical_action_id="send_report",
        normalized=n.normalize_email(["ahmed@example.test"], "x", "p"),
        execution_epoch=1,
        now=NOW,
    )
    second, created = registry.register_or_get(
        task_id="task_1",
        logical_action_id="send_report",
        normalized=n.normalize_email(["sara@example.test"], "x", "p"),
        execution_epoch=1,
        now=NOW,
    )
    assert created is True
    assert second.id != first.id


def test_find_existing_returns_none_for_unknown_fingerprint(db_session) -> None:
    registry = EffectRegistry(SqlEffectRepository(db_session))
    assert registry.find_existing("task_1", "SEND_EMAIL:doesnotexist") is None
