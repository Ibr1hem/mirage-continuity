import pytest

from mirage.simulation.scenarios import SCENARIOS, get_scenario


def test_at_least_25_scenarios_defined() -> None:
    assert len(SCENARIOS) >= 25


def test_scenario_names_are_unique() -> None:
    names = [s.name for s in SCENARIOS]
    assert len(names) == len(set(names))


def test_every_scenario_has_a_fixed_seed() -> None:
    for scenario in SCENARIOS:
        assert isinstance(scenario.seed, int)


def test_get_scenario_by_name() -> None:
    scenario = get_scenario("commit_then_timeout")
    assert scenario.name == "commit_then_timeout"


def test_get_scenario_raises_for_unknown_name() -> None:
    with pytest.raises(KeyError):
        get_scenario("not_a_real_scenario")


def test_same_scenario_definition_is_reused_across_lookups() -> None:
    a = get_scenario("expired_lease")
    b = get_scenario("expired_lease")
    assert a == b
    assert a.seed == b.seed
