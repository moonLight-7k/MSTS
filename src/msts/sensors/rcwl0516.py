from __future__ import annotations

import logging
import time
from typing import Any

from msts.models.types import RadarReading, SensorType
from msts.sensors.base import BaseSensor

logger = logging.getLogger(__name__)

try:
    from gpiozero import DigitalInputDevice

    HAS_GPIOZERO = True
except ImportError:
    HAS_GPIOZERO = False
    logger.warning("gpiozero not available — RCWL-0516 will run in mock mode")


class RCWL0516Sensor(BaseSensor[RadarReading]):
    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(SensorType.RADAR, config)
        self._gpio_pin = config.get("gpio_pin", 4)
        self._device: Any = None
        self._motion_active = False
        self._last_reading: RadarReading | None = None
        self._cooldown_seconds = config.get("cooldown_seconds", 2.0)
        self._last_trigger_time = 0.0

    def initialize(self) -> None:
        if not self._enabled:
            logger.info("RCWL-0516 disabled in config")
            return

        if not HAS_GPIOZERO:
            logger.warning("Running RCWL-0516 in mock mode (no gpiozero)")
            self._initialized = True
            return

        self._device = DigitalInputDevice(self._gpio_pin, pull_up=False)
        self._device.when_activated = self._on_motion_detected
        self._device.when_deactivated = self._on_motion_cleared
        self._initialized = True
        logger.info("RCWL-0516 initialized on GPIO %d", self._gpio_pin)

    def _on_motion_detected(self) -> None:
        self._motion_active = True
        self._last_trigger_time = time.time()

    def _on_motion_cleared(self) -> None:
        self._motion_active = False

    def read(self) -> RadarReading:
        if not self._initialized or not self._enabled:
            return self._mock_reading()

        if not HAS_GPIOZERO or self._device is None:
            return self._mock_reading()

        presence = bool(self._device.value)
        elapsed = time.time() - self._last_trigger_time
        if presence or (self._motion_active and elapsed < self._cooldown_seconds):
            reading = RadarReading(
                distance_m=0.0,
                velocity_ms=0.0,
                angle_deg=0.0,
                presence=True,
                confidence=0.7,
                timestamp=time.time(),
            )
        else:
            reading = RadarReading(
                distance_m=0.0,
                velocity_ms=0.0,
                angle_deg=0.0,
                presence=False,
                confidence=0.0,
                timestamp=time.time(),
            )

        self._last_reading = reading
        return reading

    def _mock_reading(self) -> RadarReading:
        return RadarReading(
            distance_m=0.0,
            velocity_ms=0.0,
            angle_deg=0.0,
            presence=False,
            confidence=0.0,
            timestamp=time.time(),
        )

    def shutdown(self) -> None:
        if self._device is not None:
            self._device.close()
        self._initialized = False
        logger.info("RCWL-0516 sensor shut down")
