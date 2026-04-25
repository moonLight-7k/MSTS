from __future__ import annotations

import logging
import time
from typing import Any

from msts.models.types import DHTReading, SensorType
from msts.sensors.base import BaseSensor

logger = logging.getLogger(__name__)

try:
    import adafruit_dht
    import board

    HAS_ADAFRUIT_DHT = True
except ImportError:
    HAS_ADAFRUIT_DHT = False
    board = None  # type: ignore[assignment]
    logger.warning("adafruit_dht not available — DHT22 will run in mock mode")


class DHT22Sensor(BaseSensor[DHTReading]):
    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(SensorType.DHT, config)
        self._gpio_pin = config.get("gpio_pin", 18)
        self._device: Any = None
        self._last_reading: DHTReading | None = None
        self._read_interval = config.get("read_interval_seconds", 2.0)
        self._last_read_time = 0.0

    def initialize(self) -> None:
        if not self._enabled:
            logger.info("DHT22 disabled in config")
            return

        if not HAS_ADAFRUIT_DHT:
            logger.warning("Running DHT22 in mock mode (no adafruit_dht)")
            self._initialized = True
            return

        try:
            pin = getattr(board, f"D{self._gpio_pin}")
            self._device = adafruit_dht.DHT22(pin)
            self._initialized = True
            logger.info("DHT22 initialized on GPIO %d", self._gpio_pin)
        except Exception as e:
            logger.error("DHT22 init failed: %s", e)

    def read(self) -> DHTReading:
        if not self._initialized or not self._enabled:
            return self._mock_reading()

        if not HAS_ADAFRUIT_DHT or self._device is None:
            return self._mock_reading()

        now = time.time()
        if now - self._last_read_time < self._read_interval:
            return self._last_reading or self._mock_reading()

        try:
            temperature = self._device.temperature
            humidity = self._device.humidity

            if temperature is None or humidity is None:
                raise RuntimeError("DHT22 returned None")

            reading = DHTReading(
                temperature_c=float(temperature),
                humidity_pct=float(humidity),
                timestamp=now,
            )
            self._last_reading = reading
            self._last_read_time = now
            return reading

        except RuntimeError as e:
            logger.debug("DHT22 read retry: %s", e)
            return self._last_reading or self._mock_reading()
        except Exception as e:
            logger.error("DHT22 read failed: %s", e)
            return self._last_reading or self._mock_reading()

    def _mock_reading(self) -> DHTReading:
        return DHTReading(
            temperature_c=0.0,
            humidity_pct=0.0,
            timestamp=time.time(),
        )

    def shutdown(self) -> None:
        if self._device is not None:
            self._device = None
        self._initialized = False
        logger.info("DHT22 sensor shut down")
