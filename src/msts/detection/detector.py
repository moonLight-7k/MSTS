from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from msts.models.types import BoundingBox, Detection, SensorType, VehicleClass

logger = logging.getLogger(__name__)

try:
    from ultralytics import YOLO

    HAS_YOLO = True
except ImportError:
    HAS_YOLO = False
    logger.warning("ultralytics not available — detector will return empty results")


VEHICLE_MAP = {
    2: VehicleClass.CAR,
    3: VehicleClass.MOTORCYCLE,
    5: VehicleClass.BUS,
    7: VehicleClass.TRUCK,
    1: VehicleClass.BICYCLE,
}

YOLO_VEHICLE_CLASSES = set(VEHICLE_MAP.keys())


class VehicleDetector:
    def __init__(self, config: dict[str, Any]) -> None:
        self._model_path = config.get("model_path", "yolov8n.pt")
        self._conf_threshold = config.get("confidence_threshold", 0.45)
        self._iou_threshold = config.get("iou_threshold", 0.45)
        self._target_names = set(config.get("target_classes", ["car", "bus", "truck"]))
        self._model: Any = None
        self._initialized = False
        self._inference_time_ms: float = 0.0

    def initialize(self) -> None:
        if not HAS_YOLO:
            logger.warning("YOLO not available, running in mock mode")
            self._initialized = True
            return

        model_path = Path(self._model_path)
        if not model_path.exists():
            logger.info("Downloading YOLO model: %s", self._model_path)

        self._model = YOLO(self._model_path)
        self._initialized = True
        logger.info("YOLO detector initialized: %s", self._model_path)

    def detect(self, frame: NDArray[np.uint8], frame_id: int = 0) -> list[Detection]:
        if not self._initialized:
            return []

        if self._model is None:
            return []

        if frame is None or frame.size == 0:
            logger.debug("Frame %d: empty/None frame", frame_id)
            return []

        if frame.mean() < 1.0:
            logger.debug("Frame %d: near-black (mean=%.1f), likely mock", frame_id, frame.mean())
            return []

        logger.debug(
            "Frame %d: shape=%s dtype=%s mean=%.1f",
            frame_id, frame.shape, frame.dtype, frame.mean(),
        )

        t0 = time.time()
        results = self._model(
            frame,
            conf=self._conf_threshold,
            iou=self._iou_threshold,
            verbose=False,
        )
        self._inference_time_ms = (time.time() - t0) * 1000

        detections: list[Detection] = []
        total_boxes = 0
        skipped_class = 0
        skipped_target = 0
        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue
            total_boxes += len(boxes)
            for box in boxes:
                cls_id = int(box.cls[0])
                conf = float(box.conf[0])
                if cls_id not in YOLO_VEHICLE_CLASSES:
                    skipped_class += 1
                    logger.debug(
                        "Frame %d: skipped cls=%d (%.2f) — not a vehicle class",
                        frame_id, cls_id, conf,
                    )
                    continue

                vehicle_class = VEHICLE_MAP.get(cls_id, VehicleClass.UNKNOWN)
                if vehicle_class.value not in self._target_names:
                    skipped_target += 1
                    logger.debug(
                        "Frame %d: skipped %s (%.2f) — not in target_classes",
                        frame_id, vehicle_class.value, conf,
                    )
                    continue

                xyxy = box.xyxy[0].cpu().numpy()
                detections.append(
                    Detection(
                        bbox=BoundingBox(
                            x1=float(xyxy[0]),
                            y1=float(xyxy[1]),
                            x2=float(xyxy[2]),
                            y2=float(xyxy[3]),
                        ),
                        confidence=conf,
                        vehicle_class=vehicle_class,
                        sensor_type=SensorType.CAMERA,
                        timestamp=time.time(),
                        frame_id=frame_id,
                    )
                )

        logger.debug(
            "Frame %d: YOLO raw=%d, skipped_class=%d, skipped_target=%d, "
            "vehicle_detections=%d (%.0fms)",
            frame_id, total_boxes, skipped_class, skipped_target,
            len(detections), self._inference_time_ms,
        )

        return detections

    def detect_roi(
        self, frames: list[NDArray[np.uint8]], frame_id: int = 0
    ) -> list[list[Detection]]:
        return [self.detect(f, frame_id) for f in frames]

    @property
    def inference_time_ms(self) -> float:
        return self._inference_time_ms

    def shutdown(self) -> None:
        self._model = None
        self._initialized = False
