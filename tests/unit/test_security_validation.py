import pytest

from mirage.security.validation import InputValidationError, normalize_user_message


def test_normalize_strips_leading_and_trailing_whitespace() -> None:
    assert normalize_user_message("  hi there  ") == "hi there"


def test_normalize_applies_nfc_unicode_normalization() -> None:
    decomposed = "é"  # "e" + combining acute accent
    composed = "é"  # "é"
    assert normalize_user_message(decomposed) == composed


def test_normalize_rejects_empty_message() -> None:
    with pytest.raises(InputValidationError, match="empty"):
        normalize_user_message("   ")


def test_normalize_rejects_overlong_message() -> None:
    with pytest.raises(InputValidationError, match="maximum length"):
        normalize_user_message("x" * 100, max_length=50)


def test_normalize_accepts_arabic_text() -> None:
    text = "أرسل التقرير إلى أحمد"
    assert normalize_user_message(text) == text
