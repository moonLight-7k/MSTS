from msts.models.types import BoundingBox, Detection, SensorType, VehicleClass


def test_bounding_box_properties():
    bbox = BoundingBox(x1=10, y1=20, x2=110, y2=120)
    assert bbox.width == 100
    assert bbox.height == 100
    assert bbox.area == 10000
    assert bbox.center == (60.0, 70.0)


def test_detection_creation():
    det = Detection(
        bbox=BoundingBox(x1=0, y1=0, x2=50, y2=50),
        confidence=0.85,
        vehicle_class=VehicleClass.CAR,
        sensor_type=SensorType.CAMERA,
    )
    assert det.vehicle_class == VehicleClass.CAR
    assert det.sensor_type == SensorType.CAMERA
    assert det.confidence > 0.8
