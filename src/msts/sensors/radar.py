from __future__ import annotations

import logging
import struct
import time
from typing import Any

from msts.models.types import RadarReading, SensorType
from msts.sensors.base import BaseSensor

logger = logging.getLogger(__name__)

try:
    import smbus2

    HAS_SMBUS2 = True
except ImportError:
    HAS_SMBUS2 = False
    logger.warning("smbus2 not available — radar will run in mock mode")


class RadarSensor(BaseSensor[RadarReading]):
    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(SensorType.RADAR, config)
        self._bus: Any = None
        self._i2c_bus = config.get("i2c_bus", 1)
        self._address = config.get("i2c_address", 0x08)
        self._poll_interval = config.get("poll_interval_ms", 100) / 1000.0
        self._max_range = config.get("max_range_m", 12.0)
        self._min_range = config.get("min_range_m", 0.2)
        self._last_reading: RadarReading | None = None
        self._regs = config.get("registers", {
            "presence": 0x01,
            "distance": 0x02,
            "velocity": 0x03,
            "status": 0x00,
        })

    def initialize(self) -> None:
        if not self._enabled:
            logger.info("Radar disabled in config")
            return

        if not HAS_SMBUS2:
            logger.warning("Running radar in mock mode (no smbus2)")
            self._initialized = True
            return

        self._bus = smbus2.SMBus(self._i2c_bus)
        status = self._read_status()
        if status is not None:
            self._initialized = True
            logger.info(
                "Radar initialized on I2C bus %d, addr 0x%02X",
                self._i2c_bus,
                self._address,
            )
        else:
            logger.error("Radar not responding on I2C")

    def read(self) -> RadarReading:
        if not self._initialized or not self._enabled:
            return self._mock_reading()

        if not HAS_SMBUS2 or self._bus is None:
            return self._mock_reading()

        try:
            presence_raw = self._bus.read_byte_data(
                self._address, self._regs["presence"]
            )
            distance_raw = self._bus.read_i2c_block_data(
                self._address, self._regs["distance"], 2
            )
            velocity_raw = self._bus.read_i2c_block_data(
                self._address, self._regs["velocity"], 2
            )

            distance_m = struct.unpack("<H", bytes(distance_raw))[0] / 100.0
            velocity_ms = struct.unpack("<h", bytes(velocity_raw))[0] / 100.0
            presence = bool(presence_raw)

            reading = RadarReading(
                distance_m=distance_m,
                velocity_ms=velocity_ms,
                angle_deg=0.0,
                presence=presence,
                confidence=0.8 if presence else 0.0,
                timestamp=time.time(),
            )
            self._last_reading = reading
            return reading

        except OSError as e:
            logger.error("Radar I2C read failed: %s", e)
            return self._last_reading or self._mock_reading()

    def _read_status(self) -> int | None:
        if self._bus is None:
            return None
        try:
            return self._bus.read_byte_data(self._address, self._regs["status"])
        except OSError:
            return None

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
        if self._bus is not None:
            self._bus.close()
        self._initialized = False
        logger.info("Radar sensor shut down")
