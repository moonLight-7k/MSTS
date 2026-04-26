import time

from msts.decision.engine import DecisionEngine
from msts.models.types import (
    BoundingBox,
    FusedDetection,
    VehicleClass,
    VehicleTrack,
)


def test_decision_empty():
    engine = DecisionEngine({
        "phases": [
            {"name": "north_south", "roads": ["north", "south"]},
        ],
    })
    fused = FusedDetection(detections=[], tracks=[], final_confidence=0.0)
    decision = engine.decide(fused)
    assert decision.active_phase == "north_south"
    assert decision.fallback is False


def test_fallback_mode():
    engine = DecisionEngine({
        "phases": [{"name": "ns", "roads": ["north", "south"]}],
    })
    engine.enable_fallback()
    assert engine.is_fallback is True
    decision = engine.decide(FusedDetection(
        detections=[], tracks=[], final_confidence=0.0
    ))
    assert decision.fallback is True


def test_fallback_cycles_phases():
    engine = DecisionEngine({
        "phases": [
            {"name": "ns", "roads": ["north", "south"]},
            {"name": "ew", "roads": ["east", "west"]},
        ],
    })
    engine.enable_fallback()
    d1 = engine.decide(FusedDetection(detections=[], tracks=[], final_confidence=0.0))
    d2 = engine.decide(FusedDetection(detections=[], tracks=[], final_confidence=0.0))
    assert d1.active_phase != d2.active_phase


def test_fallback_recovery():
    engine = DecisionEngine({
        "phases": [{"name": "ns", "roads": ["north", "south"]}],
        "recovery_threshold": 3,
    })
    engine.enable_fallback()
    assert engine.is_fallback is True
    for _ in range(3):
        engine.decide(FusedDetection(detections=[], tracks=[], final_confidence=0.0))
    assert engine.is_fallback is False


def test_min_green_enforcement():
    engine = DecisionEngine({
        "phases": [
            {"name": "ns", "roads": ["north", "south"]},
        ],
        "min_green_seconds": 10,
    })
    engine._phase_start_time = time.time()
    fused = FusedDetection(detections=[], tracks=[], final_confidence=0.0)
    d1 = engine.decide(fused)
    d2 = engine.decide(fused)
    assert d1.active_phase == d2.active_phase


def test_empty_phases_raises():
    import pytest
    with pytest.raises(ValueError, match="At least one traffic phase"):
        DecisionEngine({"phases": []})


def test_road_last_green_updated():
    engine = DecisionEngine({
        "phases": [
            {"name": "ns", "roads": ["north", "south"]},
        ],
        "min_green_seconds": 0,
    })
    engine._phase_start_time = 0.0
    engine.decide(FusedDetection(detections=[], tracks=[], final_confidence=0.0))
    assert engine._road_last_green["north"] > 0
    assert engine._road_last_green["south"] > 0


def test_compute_lane_states_uses_configured_roads():
    engine = DecisionEngine({
        "phases": [{"name": "ns", "roads": ["north", "south"]}],
        "min_green_seconds": 0,
    })
    engine._phase_start_time = 0.0
    fused = FusedDetection(detections=[], tracks=[], final_confidence=0.0)
    states = engine._compute_lane_states(fused)
    assert "north" in states
    assert "south" in states
    assert "east" not in states
    assert "west" not in states


def _make_track(track_id: int, vehicle_class: VehicleClass, lane: str) -> VehicleTrack:
    return VehicleTrack(
        track_id=track_id,
        bbox=BoundingBox(x1=0, y1=0, x2=10, y2=10),
        vehicle_class=vehicle_class,
        confidence=0.9,
        lane=lane,
    )


def test_scene_description_no_vehicles():
    engine = DecisionEngine({
        "phases": [{"name": "ns", "roads": ["north", "south"]}],
        "min_green_seconds": 0,
    })
    engine._phase_start_time = 0.0
    fused = FusedDetection(detections=[], tracks=[], final_confidence=0.0)
    decision = engine.decide(fused)
    assert "No vehicles detected" in decision.scene_description


def test_scene_description_with_vehicles():
    engine = DecisionEngine({
        "phases": [{"name": "ns", "roads": ["north", "south"]}],
        "min_green_seconds": 0,
    })
    engine._phase_start_time = 0.0
    tracks = [
        _make_track(1, VehicleClass.CAR, "north_lane1"),
        _make_track(2, VehicleClass.CAR, "north_lane1"),
        _make_track(3, VehicleClass.BUS, "south_lane1"),
    ]
    fused = FusedDetection(detections=[], tracks=tracks, final_confidence=0.8)
    decision = engine.decide(fused)
    desc = decision.scene_description
    assert "3 vehicle(s) detected" in desc
    assert "car" in desc
    assert "bus" in desc
    assert "Heavy vehicle" in desc


def test_scene_description_fallback():
    engine = DecisionEngine({
        "phases": [{"name": "ns", "roads": ["north", "south"]}],
    })
    engine.enable_fallback()
    tracks = [_make_track(1, VehicleClass.TRUCK, "north_lane1")]
    fused = FusedDetection(detections=[], tracks=tracks, final_confidence=0.5)
    decision = engine.decide(fused)
    assert decision.fallback is True
    assert "truck" in decision.scene_description
