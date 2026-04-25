import time

from msts.control.traffic_light import TrafficLightController
from msts.models.types import LightState, TrafficDecision, TrafficPhase


def _make_decision(green_roads):
    phases = [
        TrafficPhase(name="ns", roads=["north", "south"],
                     light_state=LightState.GREEN if "north" in green_roads else LightState.RED),
        TrafficPhase(name="ew", roads=["east", "west"],
                     light_state=LightState.GREEN if "east" in green_roads else LightState.RED),
    ]
    return TrafficDecision(
        active_phase="ns" if "north" in green_roads else "ew",
        phases=phases,
        green_road="+".join(green_roads),
        green_duration_s=10.0,
    )


def test_controller_init():
    ctrl = TrafficLightController({"traffic_lights": {}})
    ctrl.initialize()
    assert ctrl._initialized


def test_controller_apply(monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda _: None)
    ctrl = TrafficLightController({
        "traffic_lights": {
            "north": {"red": 17, "yellow": 27, "green": 22},
            "south": {"red": 5, "yellow": 6, "green": 13},
        },
        "yellow_seconds": 0.01,
        "safety_delay_seconds": 0.01,
    })
    ctrl.initialize()
    ctrl.apply(_make_decision(["north", "south"]))
    states = ctrl.get_states()
    assert states["north"] == "green"
    assert states["south"] == "green"


def test_controller_phase_transition(monkeypatch):
    transitions = []

    def mock_sleep(dur):
        transitions.append(dur)

    monkeypatch.setattr(time, "sleep", mock_sleep)
    ctrl = TrafficLightController({
        "traffic_lights": {
            "north": {"red": 17, "yellow": 27, "green": 22},
            "east": {"red": 23, "yellow": 24, "green": 25},
        },
        "yellow_seconds": 3,
        "safety_delay_seconds": 2,
    })
    ctrl.initialize()
    ctrl.apply(_make_decision(["north"]))
    ctrl.apply(_make_decision(["east"]))
    assert 3.0 in transitions
    assert 2.0 in transitions
