from mirage.simulation.network import SimulatedConnectivity


def test_defaults_to_connected() -> None:
    assert SimulatedConnectivity().is_connected() is True


def test_disconnect_and_reconnect() -> None:
    connectivity = SimulatedConnectivity()
    connectivity.disconnect()
    assert connectivity.is_connected() is False
    connectivity.reconnect()
    assert connectivity.is_connected() is True


def test_can_start_disconnected() -> None:
    assert SimulatedConnectivity(connected=False).is_connected() is False
