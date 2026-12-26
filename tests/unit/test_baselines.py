from mirage.simulation.baselines import (
    BASELINE_COMPARABLE_SCENARIOS,
    BASELINES,
    BaselineName,
    run_baseline_duplicate_check,
)
from mirage.simulation.scenarios import get_scenario


def test_mirage_never_produces_a_duplicate_for_reworded_retry() -> None:
    scenario = get_scenario("same_action_different_wording")
    result = run_baseline_duplicate_check(BaselineName.MIRAGE, scenario)
    assert result.duplicate_effect_count == 0


def test_naive_baselines_produce_a_duplicate_for_reworded_retry() -> None:
    scenario = get_scenario("same_action_different_wording")
    for baseline in BASELINES:
        if baseline == BaselineName.MIRAGE:
            continue
        result = run_baseline_duplicate_check(baseline, scenario)
        assert result.duplicate_effect_count == 1, f"{baseline} should have produced a duplicate"


def test_mirage_never_produces_a_duplicate_for_recipient_alias_retry() -> None:
    scenario = get_scenario("same_action_recipient_alias")
    result = run_baseline_duplicate_check(BaselineName.MIRAGE, scenario)
    assert result.duplicate_effect_count == 0


def test_all_comparable_scenarios_are_real_scenario_names() -> None:
    for name in BASELINE_COMPARABLE_SCENARIOS:
        get_scenario(name)  # raises KeyError if not found


def test_mirage_attempts_tool_only_once_when_deduplicated() -> None:
    scenario = get_scenario("commit_then_timeout")
    result = run_baseline_duplicate_check(BaselineName.MIRAGE, scenario)
    assert result.tool_attempt_count == 1


def test_naive_baseline_always_attempts_tool_twice() -> None:
    scenario = get_scenario("commit_then_timeout")
    result = run_baseline_duplicate_check(BaselineName.CHAT_HISTORY_TRANSFER, scenario)
    assert result.tool_attempt_count == 2
