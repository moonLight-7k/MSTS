from __future__ import annotations

import argparse
import logging
import signal
import time

from msts.control.traffic_light import TrafficLightController
from msts.decision.engine import DecisionEngine
from msts.detection.detector import VehicleDetector
from msts.detection.tracker import SORTTracker, assign_lanes
from msts.fusion.fusion_engine import FusionEngine
from msts.sensors.camera import CameraSensor
from msts.sensors.dht22 import DHT22Sensor
from msts.sensors.lidar import LidarSensor
from msts.sensors.mq135 import MQ135Sensor
from msts.sensors.rcwl0516 import RCWL0516Sensor
from msts.sensors.vl53l0x import VL53L0XSensor
from msts.utils.config import load_configs
from msts.utils.logger import DataLogger, setup_logging

logger = logging.getLogger("msts")


class MSTSPipeline:
    def __init__(self, config_dir: str = "config", video_source: str | None = None) -> None:
        self._config_dir = config_dir
        self._running = False

        app_config, lanes_config = load_configs(config_dir)
        self._config = app_config
        self._lanes = lanes_config

        cycle = app_config.system.decision_cycle_seconds
        self._cycle_seconds = cycle

        camera_cfg = app_config.camera.model_dump()
        if video_source:
            camera_cfg["video_source"] = video_source
        self._camera = CameraSensor(camera_cfg)
        self._rcwl = RCWL0516Sensor(app_config.rcwl0516.model_dump())
        self._lidar = LidarSensor(app_config.lidar.model_dump())
        self._tof = VL53L0XSensor(app_config.tof.model_dump())
        self._dht = DHT22Sensor(app_config.dht.model_dump())
        self._air = MQ135Sensor(app_config.air_quality.model_dump())
        self._detector = VehicleDetector(camera_cfg)
        self._tracker = SORTTracker(
            max_age=app_config.tracking.max_age,
            min_hits=app_config.tracking.min_hits,
            iou_threshold=app_config.tracking.iou_threshold,
        )
        self._fusion = FusionEngine(app_config.fusion.model_dump())
        self._decision = DecisionEngine({
            "weights": app_config.decision.weights.model_dump(),
            "phases": [p.model_dump() for p in app_config.traffic.phases],
            "min_green_seconds": app_config.traffic.min_green_seconds,
            "max_wait_seconds": app_config.traffic.max_wait_seconds,
            "yellow_seconds": app_config.traffic.yellow_seconds,
            "safety_delay_seconds": app_config.traffic.safety_delay_seconds,
        })
        self._controller = TrafficLightController(app_config.gpio.model_dump())

        self._data_logger = DataLogger(
            log_dir=app_config.logging.log_dir,
            sqlite_enabled=app_config.logging.sqlite_enabled,
            csv_enabled=app_config.logging.csv_enabled,
        )

        self._lane_polygons: dict[str, list[tuple[float, float]]] = {}
        self._frame_id = 0
        self._fail_safe_threshold = 3
        self._consecutive_failures = 0
        self._video_frames_per_cycle = app_config.tracking.min_hits + 2

    def initialize(self) -> None:
        logger.info("Initializing MSTS pipeline...")

        self._camera.initialize()
        self._rcwl.initialize()
        self._lidar.initialize()
        self._tof.initialize()
        self._dht.initialize()
        self._air.initialize()
        self._detector.initialize()
        self._controller.initialize()
        self._data_logger.initialize()

        if self._lanes:
            self._lane_polygons = self._build_lane_polygons()
            rois = self._extract_rois_from_lanes()
            if rois:
                self._camera.set_rois(rois)

        logger.info("All subsystems initialized")

    def run(self) -> None:
        self._running = True
        logger.info(
            "MSTS pipeline running (cycle: %ds)", self._cycle_seconds
        )

        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)

        while self._running:
            try:
                cycle_start = time.time()
                self._run_cycle()
                elapsed = time.time() - cycle_start
                sleep_time = max(0, self._cycle_seconds - elapsed)
                if sleep_time > 0:
                    time.sleep(sleep_time)
            except Exception as e:
                logger.exception("Cycle error: %s", e)
                self._consecutive_failures += 1
                self._data_logger.log_error("pipeline", str(e))

                if self._consecutive_failures >= self._fail_safe_threshold:
                    logger.critical("Fail-safe threshold reached — entering fallback")
                    self._decision.enable_fallback()
                    self._consecutive_failures = 0

    def _run_cycle(self) -> None:
        n_frames = self._video_frames_per_cycle if self._camera.is_video_mode else 1
        for i in range(n_frames):
            self._frame_id += 1
            frame = self._camera.read()
            detections = self._detector.detect(frame, self._frame_id)
            tracks = self._tracker.update(detections)

        if self._lane_polygons:
            tracks = assign_lanes(tracks, self._lane_polygons)

        radar_reading = self._rcwl.read()
        lidar_scan = self._lidar.read()
        tof_reading = self._tof.read()
        dht_reading = self._dht.read()
        air_reading = self._air.read()

        fused = self._fusion.fuse(detections, tracks, radar_reading, lidar_scan)

        decision = self._decision.decide(fused)

        self._controller.apply(decision)

        self._data_logger.log_decision(decision)
        self._data_logger.log_cycle(
            vehicle_count=len(tracks),
            detections_count=len(detections),
            confidence=fused.final_confidence,
            decision_phase=decision.active_phase,
            inference_ms=self._detector.inference_time_ms,
        )

        if not decision.fallback:
            self._consecutive_failures = 0

        logger.debug(
            "Cycle %d: %d detections, %d tracks, conf=%.2f, phase=%s (%.1fs)",
            self._frame_id,
            len(detections),
            len(tracks),
            fused.final_confidence,
            decision.active_phase,
            decision.green_duration_s,
        )
        logger.debug(
            "Scene: %s", decision.scene_description,
        )
        logger.debug(
            "Env: tof=%.0fmm, dht=%.1fC/%.1f%%, air=%s",
            tof_reading.distance_mm,
            dht_reading.temperature_c,
            dht_reading.humidity_pct,
            air_reading.quality_level,
        )

    def _build_lane_polygons(self) -> dict[str, list[tuple[float, float]]]:
        polygons: dict[str, list[tuple[float, float]]] = {}
        roads = self._lanes.get("roads", {})
        for road_data in roads.values():
            for lane in road_data.get("lanes", []):
                name = lane.get("name", "")
                poly = lane.get("polygon", [])
                if name and len(poly) >= 3:
                    polygons[name] = [(float(p[0]), float(p[1])) for p in poly]
        return polygons

    def _extract_rois_from_lanes(self) -> list[tuple[int, int, int, int]]:
        rois: list[tuple[int, int, int, int]] = []
        roads = self._lanes.get("roads", {})
        for road_data in roads.values():
            for lane in road_data.get("lanes", []):
                poly = lane.get("polygon", [])
                if len(poly) >= 2:
                    xs = [p[0] for p in poly]
                    ys = [p[1] for p in poly]
                    rois.append((
                        int(min(xs)),
                        int(min(ys)),
                        int(max(xs) - min(xs)),
                        int(max(ys) - min(ys)),
                    ))
        return rois

    def _handle_signal(self, signum: int, frame: object) -> None:
        logger.info("Received signal %d — shutting down", signum)
        self._running = False

    def shutdown(self) -> None:
        logger.info("Shutting down MSTS pipeline...")
        self._running = False

        self._camera.shutdown()
        self._rcwl.shutdown()
        self._lidar.shutdown()
        self._tof.shutdown()
        self._dht.shutdown()
        self._air.shutdown()
        self._controller.shutdown()
        self._data_logger.shutdown()

        logger.info("MSTS pipeline shut down complete")


def cli() -> None:
    parser = argparse.ArgumentParser(description="MSTS - Smart Traffic Monitoring")
    parser.add_argument(
        "--config-dir",
        default="config",
        help="Path to config directory",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
    )
    parser.add_argument(
        "--video",
        default=None,
        help="Path to video file (bypasses live camera)",
    )
    args = parser.parse_args()

    setup_logging(args.log_level)

    pipeline = MSTSPipeline(config_dir=args.config_dir, video_source=args.video)
    try:
        pipeline.initialize()
        pipeline.run()
    except KeyboardInterrupt:
        pass
    finally:
        pipeline.shutdown()


if __name__ == "__main__":
    cli()
