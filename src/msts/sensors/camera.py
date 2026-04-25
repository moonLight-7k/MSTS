from __future__ import annotations

import logging
from typing import Any

import numpy as np
from numpy.typing import NDArray

from msts.models.types import SensorType
from msts.sensors.base import BaseSensor

logger = logging.getLogger(__name__)

try:
    from picamera2 import Picamera2

    HAS_PICAMERA2 = True
except ImportError:
    HAS_PICAMERA2 = False
    logger.warning("picamera2 not available — camera will run in mock mode")


class CameraSensor(BaseSensor[NDArray[np.uint8]]):
    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(SensorType.CAMERA, config)
        self._picam: Any = None
        self._roi: list[tuple[int, int, int, int]] = []
        self._frame_count = 0
        self._width = config.get("resolution", [1920, 1080])[0]
        self._height = config.get("resolution", [1920, 1080])[1]
        self._fps = config.get("fps", 10)

    def initialize(self) -> None:
        if not self._enabled:
            logger.info("Camera disabled in config")
            return

        if not HAS_PICAMERA2:
            logger.warning("Running camera in mock mode (no picamera2)")
            self._initialized = True
            return

        self._picam = Picamera2()
        config = self._picam.create_video_configuration(
            main={"size": (self._width, self._height), "format": "RGB888"},
            controls={"FrameRate": self._fps},
        )
        self._picam.configure(config)
        self._picam.start()
        self._initialized = True
        logger.info(
            "Camera initialized: %dx%d @ %dfps", self._width, self._height, self._fps
        )

    def set_rois(self, rois: list[tuple[int, int, int, int]]) -> None:
        self._roi = rois

    def read(self) -> NDArray[np.uint8]:
        if not self._initialized or not self._enabled:
            return self._mock_frame()

        if HAS_PICAMERA2 and self._picam is not None:
            frame = self._picam.capture_array()
        else:
            frame = self._mock_frame()

        self._frame_count += 1
        return frame

    def read_roi(self) -> list[NDArray[np.uint8]]:
        frame = self.read()
        if not self._roi:
            return [frame]
        return [frame[y : y + h, x : x + w] for x, y, w, h in self._roi]

    def _mock_frame(self) -> NDArray[np.uint8]:
        return np.zeros((self._height, self._width, 3), dtype=np.uint8)

    @property
    def frame_count(self) -> int:
        return self._frame_count

    def shutdown(self) -> None:
        if self._picam is not None:
            self._picam.stop()
        self._initialized = False
        logger.info("Camera sensor shut down")
