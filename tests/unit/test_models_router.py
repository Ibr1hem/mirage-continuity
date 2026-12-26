from mirage.models.router import RoutingTarget, TaskComplexity, route_model


def test_local_only_routes_local_when_healthy() -> None:
    assert (
        route_model(
            connection_available=True,
            task_complexity=TaskComplexity.HIGH,
            local_only=True,
            local_model_healthy=True,
        )
        == RoutingTarget.LOCAL
    )


def test_local_only_abstains_when_local_unhealthy() -> None:
    assert (
        route_model(
            connection_available=True,
            task_complexity=TaskComplexity.LOW,
            local_only=True,
            local_model_healthy=False,
        )
        == RoutingTarget.ABSTAIN
    )


def test_connected_moderate_or_high_complexity_routes_cloud() -> None:
    for complexity in (TaskComplexity.MODERATE, TaskComplexity.HIGH):
        assert (
            route_model(
                connection_available=True,
                task_complexity=complexity,
                local_only=False,
                local_model_healthy=True,
            )
            == RoutingTarget.CLOUD
        )


def test_connected_low_complexity_prefers_healthy_local() -> None:
    assert (
        route_model(
            connection_available=True,
            task_complexity=TaskComplexity.LOW,
            local_only=False,
            local_model_healthy=True,
        )
        == RoutingTarget.LOCAL
    )


def test_connected_low_complexity_falls_back_to_cloud_when_local_unhealthy() -> None:
    assert (
        route_model(
            connection_available=True,
            task_complexity=TaskComplexity.LOW,
            local_only=False,
            local_model_healthy=False,
        )
        == RoutingTarget.CLOUD
    )


def test_disconnected_routes_local_when_healthy() -> None:
    assert (
        route_model(
            connection_available=False,
            task_complexity=TaskComplexity.HIGH,
            local_only=False,
            local_model_healthy=True,
        )
        == RoutingTarget.LOCAL
    )


def test_disconnected_abstains_when_local_unhealthy() -> None:
    assert (
        route_model(
            connection_available=False,
            task_complexity=TaskComplexity.HIGH,
            local_only=False,
            local_model_healthy=False,
        )
        == RoutingTarget.ABSTAIN
    )


def test_disconnected_defers_prohibited_local_effect_even_if_local_healthy() -> None:
    assert (
        route_model(
            connection_available=False,
            task_complexity=TaskComplexity.HIGH,
            local_only=False,
            local_model_healthy=True,
            requires_prohibited_local_effect=True,
        )
        == RoutingTarget.DEFER
    )
