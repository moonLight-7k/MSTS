from msts.fusion.fusion_engine import FusionEngine
from msts.models.types import (
    BoundingBox,
    Detection,
    LidarScan,
    RadarReading,
    SensorType,
    VehicleClass,
)


def test_fusion_empty_inputs():
    engine = FusionEngine({"weights": {"camera": 0.5, "radar": 0.3, "lidar": 0.2}})
    result = engine.fuse([], [], RadarReading(
        distance_m=0, velocity_ms=0, angle_deg=0, presence=False
    ), LidarScan())
    assert result.final_confidence >= 0
    assert len(result.detections) == 0


def test_fusion_with_camera_detection():
    engine = FusionEngine({"weights": {"camera": 0.5, "radar": 0.3, "lidar": 0.2}})
    dets = [Detection(
        bbox=BoundingBox(x1=10, y1=10, x2=50, y2=50),
        confidence=0.9,
        vehicle_class=VehicleClass.CAR,
        sensor_type=SensorType.CAMERA,
    )]
    radar = RadarReading(
        distance_m=5.0, velocity_ms=2.0, angle_deg=0, presence=True, confidence=0.8
    )
    lidar = LidarScan()
    result = engine.fuse(dets, [], radar, lidar)
    assert result.final_confidence > 0
    assert len(result.detections) >= 1


def test_fusion_uses_cluster_distance_config():
    engine = FusionEngine({
        "weights": {"camera": 0.5, "radar": 0.3, "lidar": 0.2},
        "cluster_distance_m": 1.0,
    })
    assert engine._cluster_distance_threshold == 1.0
