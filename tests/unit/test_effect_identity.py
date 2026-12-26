from mirage.application.contact_directory import ContactDirectory
from mirage.execution.effect_identity import compute_semantic_fingerprint
from mirage.execution.effect_normalizer import EffectNormalizer


def _normalizer() -> EffectNormalizer:
    return EffectNormalizer(ContactDirectory.from_json_file())


def test_fingerprint_is_prefixed_with_effect_type() -> None:
    normalized = _normalizer().normalize_email(["ahmed@example.test"], "x", "p")
    fingerprint = compute_semantic_fingerprint("task_1", "send_to_ahmed", normalized)
    assert fingerprint.startswith("SEND_EMAIL:")


def test_fingerprint_is_deterministic() -> None:
    normalized = _normalizer().normalize_email(["ahmed@example.test"], "final report", "deliver_summary")
    a = compute_semantic_fingerprint("task_1", "send_to_ahmed", normalized)
    b = compute_semantic_fingerprint("task_1", "send_to_ahmed", normalized)
    assert a == b


def test_equivalent_wording_produces_same_identity() -> None:
    """Spec section 23.5: different wording, same recipient/purpose -> equivalent."""
    n = _normalizer()
    variant_a = n.normalize_email(
        recipients=["Ahmed <AHMED@example.test>"], subject=" Final Report ", purpose="deliver_summary"
    )
    variant_b = n.normalize_email(
        recipients=["ahmed@example.test"], subject="final   report", purpose="Deliver Summary"
    )
    variant_c = n.normalize_email(
        recipients=["Ahmad"], subject="FINAL REPORT", purpose="deliver_summary"
    )
    fp_a = compute_semantic_fingerprint("task_1", "send_summary_to_ahmed", variant_a)
    fp_b = compute_semantic_fingerprint("task_1", "send_summary_to_ahmed", variant_b)
    fp_c = compute_semantic_fingerprint("task_1", "send_summary_to_ahmed", variant_c)
    assert fp_a == fp_b == fp_c


def test_recipient_alias_maps_to_same_identity() -> None:
    n = _normalizer()
    fps = {
        compute_semantic_fingerprint(
            "task_1", "send_to_ahmed", n.normalize_email([alias], "x", "p")
        )
        for alias in ("Ahmed", "Ahmad", "أحمد", "AHMED@example.test")
    }
    assert len(fps) == 1


def test_different_recipient_produces_different_identity() -> None:
    n = _normalizer()
    fp_ahmed = compute_semantic_fingerprint(
        "task_1", "send_report", n.normalize_email(["ahmed@example.test"], "x", "p")
    )
    fp_sara = compute_semantic_fingerprint(
        "task_1", "send_report", n.normalize_email(["sara@example.test"], "x", "p")
    )
    assert fp_ahmed != fp_sara


def test_different_attachment_content_hash_produces_different_identity() -> None:
    n = _normalizer()
    fp_v1 = compute_semantic_fingerprint(
        "task_1",
        "send_report",
        n.normalize_email(["ahmed@example.test"], "x", "p", attachment_hashes=["sha256:v1"]),
    )
    fp_v2 = compute_semantic_fingerprint(
        "task_1",
        "send_report",
        n.normalize_email(["ahmed@example.test"], "x", "p", attachment_hashes=["sha256:v2"]),
    )
    assert fp_v1 != fp_v2


def test_different_logical_action_produces_different_identity() -> None:
    n = _normalizer()
    normalized = n.normalize_email(["ahmed@example.test"], "x", "p")
    fp_1 = compute_semantic_fingerprint("task_1", "send_summary_to_ahmed", normalized)
    fp_2 = compute_semantic_fingerprint("task_1", "send_invoice_to_ahmed", normalized)
    assert fp_1 != fp_2


def test_different_task_produces_different_identity() -> None:
    n = _normalizer()
    normalized = n.normalize_email(["ahmed@example.test"], "x", "p")
    fp_1 = compute_semantic_fingerprint("task_1", "send_report", normalized)
    fp_2 = compute_semantic_fingerprint("task_2", "send_report", normalized)
    assert fp_1 != fp_2


def test_different_calendar_time_produces_different_identity() -> None:
    from datetime import UTC, datetime

    n = _normalizer()
    fp_a = compute_semantic_fingerprint(
        "task_1",
        "schedule_kickoff",
        n.normalize_calendar_event(
            ["ahmed@example.test"], datetime(2026, 1, 1, 10, tzinfo=UTC), "Kickoff", "schedule"
        ),
    )
    fp_b = compute_semantic_fingerprint(
        "task_1",
        "schedule_kickoff",
        n.normalize_calendar_event(
            ["ahmed@example.test"], datetime(2026, 1, 1, 11, tzinfo=UTC), "Kickoff", "schedule"
        ),
    )
    assert fp_a != fp_b


def test_different_target_resource_produces_different_identity() -> None:
    n = _normalizer()
    fp_a = compute_semantic_fingerprint(
        "task_1", "save_summary", n.normalize_create_file("report_v1.txt", "sha256:abc", "save")
    )
    fp_b = compute_semantic_fingerprint(
        "task_1", "save_summary", n.normalize_create_file("report_v2.txt", "sha256:abc", "save")
    )
    assert fp_a != fp_b
