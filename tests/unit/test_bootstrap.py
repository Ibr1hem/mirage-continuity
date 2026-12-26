"""Phase 00 smoke tests: packages import, settings load, API app builds."""

from __future__ import annotations

import mirage
from mirage.config.settings import MirageSettings, get_settings
from mirage.security.redaction import redact_event


def test_mirage_package_imports() -> None:
    assert mirage is not None


def test_settings_load_with_defaults(monkeypatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    get_settings.cache_clear()
    settings = get_settings()
    assert isinstance(settings, MirageSettings)
    assert settings.mirage_local_model == "qwen3:4b"
    assert settings.mirage_dev_routes is False


def test_redaction_strips_secret_like_keys() -> None:
    event = redact_event({"api_key": "sk-live-123", "task_id": "task_1"})
    assert event["api_key"] == "[REDACTED]"
    assert event["task_id"] == "task_1"


def test_redaction_drops_verbose_prompt_fields() -> None:
    event = redact_event({"prompt": "full prompt text", "effect_id": "eff_1"})
    assert "prompt" not in event
    assert event["effect_id"] == "eff_1"


def test_api_app_imports() -> None:
    from mirage_api.main import app

    assert app.title == "MIRAGE API"
