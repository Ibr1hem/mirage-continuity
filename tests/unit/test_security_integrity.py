from mirage.security.integrity import (
    canonical_json_dumps,
    content_hash,
    sha256_hex,
    verify_content_hash,
)


def test_canonical_json_dumps_sorts_keys_deterministically() -> None:
    a = canonical_json_dumps({"b": 1, "a": 2})
    b = canonical_json_dumps({"a": 2, "b": 1})
    assert a == b == '{"a":2,"b":1}'


def test_canonical_json_dumps_is_compact() -> None:
    assert canonical_json_dumps({"x": [1, 2, 3]}) == '{"x":[1,2,3]}'


def test_sha256_hex_matches_known_vector() -> None:
    assert sha256_hex("") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"


def test_content_hash_is_deterministic_regardless_of_key_order() -> None:
    h1 = content_hash({"to": "ahmed", "subject": "final report"})
    h2 = content_hash({"subject": "final report", "to": "ahmed"})
    assert h1 == h2
    assert h1.startswith("sha256:")


def test_content_hash_differs_for_different_content() -> None:
    assert content_hash({"to": "ahmed"}) != content_hash({"to": "sara"})


def test_verify_content_hash() -> None:
    value = {"a": 1}
    h = content_hash(value)
    assert verify_content_hash(value, h)
    assert not verify_content_hash({"a": 2}, h)
