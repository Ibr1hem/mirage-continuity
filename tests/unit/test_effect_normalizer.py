from datetime import UTC, datetime, timedelta, timezone

from mirage.application.contact_directory import ContactDirectory
from mirage.domain.enums import EffectType
from mirage.execution.effect_normalizer import EffectNormalizer


def _normalizer() -> EffectNormalizer:
    return EffectNormalizer(ContactDirectory.from_json_file())


def test_normalize_email_extracts_address_from_display_name() -> None:
    result = _normalizer().normalize_email(
        recipients=["Ahmed <AHMED@example.test>"],
        subject=" Final Report ",
        purpose="deliver_summary",
        attachment_hashes=["sha256:abc"],
    )
    assert result.effect_type == EffectType.SEND_EMAIL
    assert result.canonical_target == {"recipients": ["ahmed@example.test"]}
    assert result.canonical_payload["subject"] == "final report"
    assert result.canonical_payload["purpose"] == "deliver_summary"


def test_normalize_email_resolves_recipient_alias() -> None:
    for raw in ("Ahmad", "أحمد", "AHMED"):
        result = _normalizer().normalize_email(
            recipients=[raw], subject="x", purpose="p"
        )
        assert result.canonical_target == {"recipients": ["ahmed@example.test"]}


def test_normalize_email_sorts_and_dedupes_recipients() -> None:
    result = _normalizer().normalize_email(
        recipients=["Sara <sara@example.test>", "Ahmed <ahmed@example.test>", "ahmed@example.test"],
        subject="x",
        purpose="p",
    )
    assert result.canonical_target["recipients"] == ["ahmed@example.test", "sara@example.test"]


def test_normalize_email_sorts_attachment_hashes() -> None:
    result = _normalizer().normalize_email(
        recipients=["ahmed@example.test"],
        subject="x",
        purpose="p",
        attachment_hashes=["sha256:zzz", "sha256:aaa"],
    )
    assert result.canonical_payload["attachment_hashes"] == ["sha256:aaa", "sha256:zzz"]


def test_normalize_email_unknown_recipient_falls_back_to_lowercased_literal() -> None:
    result = _normalizer().normalize_email(
        recipients=["Totally Unknown Person"], subject="x", purpose="p"
    )
    assert result.canonical_target["recipients"] == ["totally unknown person"]


def test_normalize_create_file_normalizes_path_separators_and_case() -> None:
    result = _normalizer().normalize_create_file(
        path="Reports\\Summary.TXT", content_hash="sha256:abc", purpose="Save Summary"
    )
    assert result.effect_type == EffectType.CREATE_FILE
    assert result.canonical_target == {"path": "reports/summary.txt"}
    assert result.canonical_payload["purpose"] == "save_summary"


def test_normalize_update_file_has_distinct_effect_type_from_create() -> None:
    create = _normalizer().normalize_create_file("a.txt", "sha256:1", "p")
    update = _normalizer().normalize_update_file("a.txt", "sha256:1", "p")
    assert create.effect_type != update.effect_type


def test_normalize_calendar_event_sorts_attendees_and_normalizes_time_to_utc() -> None:
    plus_two = timezone(timedelta(hours=2))
    result = _normalizer().normalize_calendar_event(
        attendees=["Sara", "Ahmed"],
        start_time=datetime(2026, 1, 1, 14, 0, tzinfo=plus_two),
        title=" Kickoff  Meeting ",
        purpose="schedule kickoff",
    )
    assert result.canonical_target["attendees"] == ["ahmed@example.test", "sara@example.test"]
    assert result.canonical_target["start_time"] == datetime(2026, 1, 1, 12, 0, tzinfo=UTC).isoformat()
    assert result.canonical_payload["title"] == "kickoff meeting"
