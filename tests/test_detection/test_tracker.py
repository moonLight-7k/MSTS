import pytest

from msts.detection.tracker import SORTTracker, _point_in_polygon, assign_lanes
from msts.models.types import BoundingBox, Detection, SensorType, VehicleClass, VehicleTrack


def _make_detection(x1, y1, x2, y2, conf=0.9):
    return Detection(
        bbox=BoundingBox(x1=x1, y1=y1, x2=x2, y2=y2),
        confidence=conf,
        vehicle_class=VehicleClass.CAR,
        sensor_type=SensorType.CAMERA,
    )


def test_iou_perfect_overlap():
    from msts.detection.tracker import _iou
    a = BoundingBox(x1=0, y1=0, x2=100, y2=100)
    assert _iou(a, a) == pytest.approx(1.0)


def test_iou_no_overlap():
    from msts.detection.tracker import _iou
    a = BoundingBox(x1=0, y1=0, x2=10, y2=10)
    b = BoundingBox(x1=20, y1=20, x2=30, y2=30)
    assert _iou(a, b) == pytest.approx(0.0)


def test_sort_tracker_empty():
    tracker = SORTTracker(max_age=5, min_hits=1)
    results = tracker.update([])
    assert results == []


def test_sort_tracker_tracks():
    tracker = SORTTracker(max_age=5, min_hits=1)
    dets = [_make_detection(10, 10, 50, 50)]
    for _ in range(3):
        tracker.update(dets)
    results = tracker.update(dets)
    assert len(results) >= 1


def test_tracker_filters_bbox_none():
    tracker = SORTTracker(max_age=5, min_hits=1)
    valid = _make_detection(10, 10, 50, 50)
    invalid = Detection(
        bbox=None, confidence=0.5, vehicle_class=None, sensor_type=SensorType.RADAR
    )
    for _ in range(3):
        tracker.update([valid, invalid])
    results = tracker.update([valid, invalid])
    assert all(t.bbox is not None for t in results)


def test_point_in_polygon():
    square = [(0, 0), (100, 0), (100, 100), (0, 100)]
    assert _point_in_polygon(50, 50, square) is True
    assert _point_in_polygon(150, 150, square) is False


def test_assign_lanes():
    square = [(0, 0), (100, 0), (100, 100), (0, 100)]
    track = VehicleTrack(
        track_id=1,
        bbox=BoundingBox(x1=30, y1=30, x2=70, y2=70),
        vehicle_class=VehicleClass.CAR,
        confidence=0.9,
        lane=None,
    )
    result = assign_lanes([track], {"north_lane": square})
    assert result[0].lane == "north_lane"


def test_assign_lanes_no_match():
    square = [(0, 0), (100, 0), (100, 100), (0, 100)]
    track = VehicleTrack(
        track_id=1,
        bbox=BoundingBox(x1=200, y1=200, x2=300, y2=300),
        vehicle_class=VehicleClass.CAR,
        confidence=0.9,
        lane=None,
    )
    result = assign_lanes([track], {"north_lane": square})
    assert result[0].lane is None
