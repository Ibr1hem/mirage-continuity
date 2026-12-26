from mirage.simulation.failure_injector import FailureInjector


def test_same_seed_produces_same_id_sequence() -> None:
    """Spec section 26: every scenario must be reproducible with a seed."""
    a = FailureInjector(seed=42)
    b = FailureInjector(seed=42)
    ids_a = [a.next_id("msg") for _ in range(5)]
    ids_b = [b.next_id("msg") for _ in range(5)]
    assert ids_a == ids_b


def test_different_seeds_produce_different_sequences() -> None:
    a = FailureInjector(seed=1)
    b = FailureInjector(seed=2)
    assert a.next_id("msg") != b.next_id("msg")


def test_sequential_ids_from_same_injector_are_distinct() -> None:
    injector = FailureInjector(seed=42)
    ids = [injector.next_id("msg") for _ in range(10)]
    assert len(set(ids)) == 10


def test_id_is_prefixed() -> None:
    injector = FailureInjector(seed=42)
    assert injector.next_id("evt").startswith("evt_")
