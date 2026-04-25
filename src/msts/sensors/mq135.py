from __future__ import annotations

import logging
import time
from typing import Any

from msts.models.types import AirQualityReading, SensorType
from msts.sensors.base import BaseSensor

logger = logging.getLogger(__name__)

try:
    from gpiozero import DigitalInputDevice

    HAS_GPIOZERO = True
except ImportError:
    HAS_GPIOZERO = False
    logger.warning("gpiozero not available — MQ-135 will run in mock mode")


class MQ135Sensor(BaseSensor[AirQualityReading]):
    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(SensorType.AIR_QUALITY, config)
        self._gpio_pin = config.get("gpio_pin", 24)
        self._device: Any = None
        self._last_reading: AirQualityReading | None = None
        self._warmup_seconds = config.get("warmup_seconds", 20)
        self._init_time = 0.0

    def initialize(self) -> None:
        if not self._enabled:
            logger.info("MQ-135 disabled in config")
            return

        if not HAS_GPIOZERO:
            logger.warning("Running MQ-135 in mock mode (no gpiozero)")
            self._initialized = True
            return

        self._device = DigitalInputDevice(self._gpio_pin, pull_up=False)
        self._init_time = time.time()
        self._initialized = True
        logger.info(
            "MQ-135 initialized on GPIO %d (warmup: %ds)",
            self._gpio_pin,
            self._warmup_seconds,
        )

    def read(self) -> AirQualityReading:
        if not self._initialized or not self._enabled:
            return self._mock_reading()

        if not HAS_GPIOZERO or self._device is None:
            return self._mock_reading()

        elapsed = time.time() - self._init_time
        warmed_up = elapsed >= self._warmup_seconds
        if not warmed_up:
            logger.debug("MQ-135 warming up (%.0fs remaining)", self._warmup_seconds - elapsed)

        digital_value = bool(self._device.value)

        quality_level = "unknown"
        if warmed_up:
            quality_level = "poor" if digital_value else "good"

        reading = AirQualityReading(
            digital_value=digital_value,
            ppm_estimate=0.0,
            quality_level=quality_level,
            warmed_up=warmed_up,
            timestamp=time.time(),
        )
        self._last_reading = reading
        return reading

    def _mock_reading(self) -> AirQualityReading:
        return AirQualityReading(
            digital_value=False,
            ppm_estimate=0.0,
            quality_level="unknown",
            warmed_up=False,
            timestamp=time.time(),
        )

    def shutdown(self) -> None:
        if self._device is not None:
            self._device.close()
        self._initialized = False
        logger.info("MQ-135 sensor shut down")
