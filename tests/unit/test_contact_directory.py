from mirage.application.contact_directory import ContactDirectory


def test_resolves_by_primary_name() -> None:
    directory = ContactDirectory.from_json_file()
    contact = directory.resolve("Ahmed")
    assert contact is not None
    assert contact.email == "ahmed@example.test"


def test_resolves_by_english_alias() -> None:
    directory = ContactDirectory.from_json_file()
    contact = directory.resolve("Ahmad")
    assert contact is not None
    assert contact.email == "ahmed@example.test"


def test_resolves_by_arabic_alias() -> None:
    directory = ContactDirectory.from_json_file()
    contact = directory.resolve("أحمد")
    assert contact is not None
    assert contact.email == "ahmed@example.test"


def test_resolution_is_case_insensitive() -> None:
    directory = ContactDirectory.from_json_file()
    assert directory.resolve("AHMED") is not None
    assert directory.resolve("ahmad") is not None


def test_unknown_name_returns_none() -> None:
    directory = ContactDirectory.from_json_file()
    assert directory.resolve("Nobody Known") is None


def test_empty_directory_resolves_nothing() -> None:
    directory = ContactDirectory.empty()
    assert directory.resolve("Ahmed") is None
