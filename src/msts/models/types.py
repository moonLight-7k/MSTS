from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

import numpy as np
from numpy.typing import NDArray


class VehicleClass(StrEnum):
    CAR = "car"
    BUS = "bus"
    TRUCK = "truck"
    MOTORCYCLE = "motorcycle"
    BICYCLE = "bicycle"
    UNKNOWN = "unknown"


class LightState(StrEnum):
    RED = "red"
    YELLOW = "yellow"
    GREEN = "green"


class SensorType(StrEnum):
    CAMERA = "camera"
    RADAR = "radar"
    LIDAR = "lidar"
    TOF = "tof"
    DHT = "dht"
    AIR_QUALITY = "air_quality"


class RoadDirection(StrEnum):
    NORTH = "north"
    SOUTH = "south"
    EAST = "east"
    WEST = "west"


@dataclass(frozen=True)
class BoundingBox:
    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def width(self) -> float:
        return self.x2 - self.x1

    @property
    def height(self) -> float:
        return self.y2 - self.y1

    @property
    def center(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2)

    @property
    def area(self) -> float:
        return self.width * self.height


@dataclass
class Detection:
    bbox: BoundingBox | None
    confidence: float
    vehicle_class: VehicleClass | None
    sensor_type: SensorType
    timestamp: float = 0.0
    frame_id: int = 0


@dataclass
class RadarReading:
    distance_m: float
    velocity_ms: float
    angle_deg: float
    presence: bool
    confidence: float = 0.0
    timestamp: float = 0.0
    raw_data: bytes | None = None


@dataclass
class ToFReading:
    distance_mm: float
    signal_rate: float
    range_status: int
    in_range: bool
    confidence: float = 0.0
    timestamp: float = 0.0


@dataclass
class DHTReading:
    temperature_c: float
    humidity_pct: float
    timestamp: float = 0.0


@dataclass
class AirQualityReading:
    digital_value: bool
    ppm_estimate: float
    quality_level: str
    warmed_up: bool
    timestamp: float = 0.0


@dataclass(frozen=True)
class LidarPoint:
    angle_deg: float
    distance_m: float
    intensity: float = 0.0


@dataclass
class LidarScan:
    points: list[LidarPoint] = field(default_factory=list)
    timestamp: float = 0.0
    scan_id: int = 0

    @property
    def angles(self) -> NDArray[np.float64]:
        return np.array([p.angle_deg for p in self.points])

    @property
    def distances(self) -> NDArray[np.float64]:
        return np.array([p.distance_m for p in self.points])

    def filter_range(self, min_m: float = 0.0, max_m: float = float("inf")) -> LidarScan:
        filtered = [p for p in self.points if min_m <= p.distance_m <= max_m]
        return LidarScan(points=filtered, timestamp=self.timestamp, scan_id=self.scan_id)


@dataclass
class VehicleTrack:
    track_id: int
    bbox: BoundingBox
    vehicle_class: VehicleClass
    confidence: float
    age: int = 0
    hits: int = 0
    velocity: NDArray[np.float64] | None = None
    lane: str | None = None


@dataclass
class FusedDetection:
    detections: list[Detection]
    tracks: list[VehicleTrack]
    final_confidence: float
    source_weights: dict[SensorType, float] = field(default_factory=dict)
    timestamp: float = 0.0


@dataclass
class LaneState:
    lane_name: str
    road: str
    vehicle_count: int = 0
    queue_length: int = 0
    avg_waiting_time_s: float = 0.0
    tracks: list[VehicleTrack] = field(default_factory=list)


@dataclass
class TrafficPhase:
    name: str
    roads: list[str]
    light_state: LightState = LightState.RED
    remaining_seconds: float = 0.0


@dataclass
class TrafficDecision:
    active_phase: str
    phases: list[TrafficPhase]
    green_road: str
    green_duration_s: float
    scores: dict[str, float] = field(default_factory=dict)
    timestamp: float = 0.0
    fallback: bool = False
    scene_description: str = ""
