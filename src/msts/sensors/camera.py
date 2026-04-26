from __future__ import annotations

import logging
from pathlib import Path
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

try:
    import cv2

    HAS_CV2 = True
except ImportError:
    HAS_CV2 = False


class CameraSensor(BaseSensor[NDArray[np.uint8]]):
    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(SensorType.CAMERA, config)
        self._picam: Any = None
        self._video_cap: Any = None
        self._video_source: str | None = config.get("video_source")
        self._roi: list[tuple[int, int, int, int]] = []
        self._frame_count = 0
        self._width = config.get("resolution", [1920, 1080])[0]
        self._height = config.get("resolution", [1920, 1080])[1]
        self._fps = config.get("fps", 10)

    def initialize(self) -> None:
        if not self._enabled:
            logger.info("Camera disabled in config")
            return

        if self._video_source:
            self._init_video(self._video_source)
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

    def _init_video(self, source: str) -> None:
        if not HAS_CV2:
            logger.error("opencv-python required for video input")
            self._initialized = True
            return

        path = Path(source)
        if not path.exists():
            logger.error("Video file not found: %s", source)
            self._initialized = True
            return

        self._video_cap = cv2.VideoCapture(str(path))
        if not self._video_cap.isOpened():
            logger.error("Failed to open video: %s", source)
            self._video_cap = None
            self._initialized = True
            return

        self._initialized = True
        logger.info("Video source initialized: %s", source)

    def set_rois(self, rois: list[tuple[int, int, int, int]]) -> None:
        self._roi = rois

    def read(self) -> NDArray[np.uint8]:
        if not self._initialized or not self._enabled:
            return self._mock_frame()

        if self._video_cap is not None:
            return self._read_video_frame()

        if HAS_PICAMERA2 and self._picam is not None:
            frame = self._picam.capture_array()
            if HAS_CV2:
                frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
        else:
            frame = self._mock_frame()

        self._frame_count += 1
        return frame

    def _read_video_frame(self) -> NDArray[np.uint8]:
        ret, frame = self._video_cap.read()
        if not ret:
            self._video_cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ret, frame = self._video_cap.read()
            if not ret:
                self._video_cap.release()
                self._video_cap = None
                return self._mock_frame()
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
    def is_video_mode(self) -> bool:
        return self._video_cap is not None

    @property
    def frame_count(self) -> int:
        return self._frame_count

    def shutdown(self) -> None:
        if self._video_cap is not None:
            self._video_cap.release()
        if self._picam is not None:
            self._picam.stop()
        self._initialized = False
        logger.info("Camera sensor shut down")
