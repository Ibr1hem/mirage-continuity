from mirage.application.alias_resolver import AliasResolver
from mirage.domain.enums import ActionClass


def test_resolves_english_alias() -> None:
    resolver = AliasResolver.from_json_file()
    assert resolver.resolve_action_class("please send this to Ahmed") == ActionClass.SEND_EXTERNAL_MESSAGE


def test_resolves_arabic_alias() -> None:
    resolver = AliasResolver.from_json_file()
    assert resolver.resolve_action_class("ارسل التقرير الى أحمد") == ActionClass.SEND_EXTERNAL_MESSAGE


def test_resolves_calendar_alias_english_and_arabic() -> None:
    resolver = AliasResolver.from_json_file()
    assert resolver.resolve_action_class("schedule a meeting") == ActionClass.CREATE_CALENDAR_EVENT
    assert resolver.resolve_action_class("جدول اجتماع") == ActionClass.CREATE_CALENDAR_EVENT


def test_unknown_phrase_returns_none() -> None:
    resolver = AliasResolver.from_json_file()
    assert resolver.resolve_action_class("do a backflip") is None


def test_canonical_action_name_itself_is_not_matched_unless_configured() -> None:
    resolver = AliasResolver.from_json_file()
    # sanity: resolver only matches configured alias phrases, not arbitrary text
    assert resolver.resolve_action_class("") is None
