from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class SystemConfig(BaseModel):
    name: str = "MSTS"
    log_level: str = "INFO"
    decision_cycle_seconds: int = 5
    fail_safe_mode: str = "fixed_timer"
    hardware_platform: str = "rpi5"


class CameraConfig(BaseModel):
    enabled: bool = True
    resolution: list[int] = Field(default_factory=lambda: [1920, 1080])
    fps: int = 10
    roi_enabled: bool = True
    model_path: str = "data/models/yolov8n.pt"
    confidence_threshold: float = 0.45
    iou_threshold: float = 0.45
    target_classes: list[str] = Field(
        default_factory=lambda: ["car", "bus", "truck", "motorcycle", "bicycle"]
    )


class RCWL0516Config(BaseModel):
    enabled: bool = True
    gpio_pin: int = 4
    cooldown_seconds: float = 2.0


class LidarConfig(BaseModel):
    enabled: bool = True
    model: str = "X4"
    port: str = "/dev/ttyUSB0"
    baudrate: int = 128000
    sample_rate: int = 5
    scan_frequency: float = 10.0
    range_min: float = 0.12
    range_max: float = 10.0
    angle_min: float = -180.0
    angle_max: float = 180.0


class ToFConfig(BaseModel):
    enabled: bool = True
    i2c_bus: int = 1
    i2c_address: int = 0x29
    max_range_mm: int = 1200
    min_range_mm: int = 30


class DHTConfig(BaseModel):
    enabled: bool = True
    gpio_pin: int = 18
    read_interval_seconds: float = 2.0


class AirQualityConfig(BaseModel):
    enabled: bool = True
    gpio_pin: int = 24
    warmup_seconds: int = 20


class TrackingConfig(BaseModel):
    algorithm: str = "SORT"
    max_age: int = 30
    min_hits: int = 3
    iou_threshold: float = 0.3


class PhaseConfig(BaseModel):
    name: str
    roads: list[str]


class TrafficConfig(BaseModel):
    intersection_type: str = "2way"
    min_green_seconds: int = 10
    max_wait_seconds: int = 120
    yellow_seconds: int = 3
    safety_delay_seconds: int = 2
    phases: list[PhaseConfig] = Field(default_factory=list)


class FusionWeights(BaseModel):
    camera: float = 0.5
    radar: float = 0.3
    lidar: float = 0.2


class FusionConfig(BaseModel):
    weights: FusionWeights = Field(default_factory=FusionWeights)
    min_confidence: float = 0.3
    cluster_distance_m: float = 0.5


class DecisionWeights(BaseModel):
    vehicle_count: float = 0.5
    waiting_time: float = 0.3
    queue_length: float = 0.2


class DecisionConfig(BaseModel):
    weights: DecisionWeights = Field(default_factory=DecisionWeights)


class LoggingConfig(BaseModel):
    sqlite_enabled: bool = True
    csv_enabled: bool = True
    log_dir: str = "data/logs"
    rotation_mb: int = 100


class GPIOPins(BaseModel):
    red: int
    yellow: int
    green: int


class GPIOConfig(BaseModel):
    traffic_lights: dict[str, GPIOPins] = Field(default_factory=dict)


class AppConfig(BaseModel):
    system: SystemConfig = Field(default_factory=SystemConfig)
    camera: CameraConfig = Field(default_factory=CameraConfig)
    rcwl0516: RCWL0516Config = Field(default_factory=RCWL0516Config)
    lidar: LidarConfig = Field(default_factory=LidarConfig)
    tof: ToFConfig = Field(default_factory=ToFConfig)
    dht: DHTConfig = Field(default_factory=DHTConfig)
    air_quality: AirQualityConfig = Field(default_factory=AirQualityConfig)
    tracking: TrackingConfig = Field(default_factory=TrackingConfig)
    traffic: TrafficConfig = Field(default_factory=TrafficConfig)
    fusion: FusionConfig = Field(default_factory=FusionConfig)
    decision: DecisionConfig = Field(default_factory=DecisionConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    gpio: GPIOConfig = Field(default_factory=GPIOConfig)


def load_config(config_path: str | Path) -> AppConfig:
    path = Path(config_path)
    if not path.exists():
        logging.warning("Config file not found: %s — using defaults", path)
        return AppConfig()

    with open(path) as f:
        raw: dict[str, Any] = yaml.safe_load(f) or {}

    return AppConfig(**raw)


def load_configs(config_dir: str | Path) -> tuple[AppConfig, dict[str, Any]]:
    config_dir = Path(config_dir)

    app_config = load_config(config_dir / "default.yaml")

    lanes_raw: dict[str, Any] = {}
    lanes_path = config_dir / "lanes.yaml"
    if lanes_path.exists():
        with open(lanes_path) as f:
            lanes_raw = yaml.safe_load(f) or {}

    return app_config, lanes_raw
