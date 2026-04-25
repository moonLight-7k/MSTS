import time

from msts.decision.engine import DecisionEngine
from msts.models.types import FusedDetection


def test_decision_empty():
    engine = DecisionEngine({
        "phases": [
            {"name": "north_south", "roads": ["north", "south"]},
            {"name": "east_west", "roads": ["east", "west"]},
        ],
    })
    fused = FusedDetection(detections=[], tracks=[], final_confidence=0.0)
    decision = engine.decide(fused)
    assert decision.active_phase in ["north_south", "east_west"]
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
            {"name": "ew", "roads": ["east", "west"]},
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
            {"name": "ew", "roads": ["east", "west"]},
        ],
        "min_green_seconds": 0,
    })
    engine._phase_start_time = 0.0
    engine.decide(FusedDetection(detections=[], tracks=[], final_confidence=0.0))
    assert engine._road_last_green["north"] > 0
    assert engine._road_last_green["south"] > 0
