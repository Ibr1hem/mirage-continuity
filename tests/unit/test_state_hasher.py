from mirage.continuity.state_hasher import compute_state_hash


def _base_kwargs() -> dict:
    return dict(
        task_id="task_1",
        branch_id="branch_1",
        sequence=1,
        plan_version=1,
        completed_step_ids=("step_1", "step_2"),
        active_step_id="step_3",
        verified_facts=("report_v2 exists",),
        assumptions=(),
        pending_actions=(),
        uncertain_effect_ids=("effect_1",),
    )


def test_deterministic() -> None:
    a = compute_state_hash(**_base_kwargs())
    b = compute_state_hash(**_base_kwargs())
    assert a == b


def test_order_of_list_fields_does_not_affect_hash() -> None:
    kwargs_a = _base_kwargs()
    kwargs_b = {**kwargs_a, "completed_step_ids": ("step_2", "step_1")}
    assert compute_state_hash(**kwargs_a) == compute_state_hash(**kwargs_b)


def test_different_active_step_produces_different_hash() -> None:
    kwargs_a = _base_kwargs()
    kwargs_b = {**kwargs_a, "active_step_id": "step_4"}
    assert compute_state_hash(**kwargs_a) != compute_state_hash(**kwargs_b)


def test_different_task_id_produces_different_hash() -> None:
    kwargs_a = _base_kwargs()
    kwargs_b = {**kwargs_a, "task_id": "task_2"}
    assert compute_state_hash(**kwargs_a) != compute_state_hash(**kwargs_b)


def test_different_uncertain_effects_produce_different_hash() -> None:
    kwargs_a = _base_kwargs()
    kwargs_b = {**kwargs_a, "uncertain_effect_ids": ()}
    assert compute_state_hash(**kwargs_a) != compute_state_hash(**kwargs_b)
