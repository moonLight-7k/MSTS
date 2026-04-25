from __future__ import annotations

import logging
import time
from typing import Any

from msts.models.types import SensorType, ToFReading
from msts.sensors.base import BaseSensor

logger = logging.getLogger(__name__)

try:
    import smbus2

    HAS_SMBUS2 = True
except ImportError:
    HAS_SMBUS2 = False
    logger.warning("smbus2 not available — VL53L0X will run in mock mode")

VL53L0X_DEFAULT_ADDRESS = 0x29
REG_SYSRANGE_START = 0x00
REG_SYSTEM_INTERRUPT_CONFIG_GPIO = 0x0A
REG_SYSTEM_INTERRUPT_CLEAR = 0x0B
REG_RESULT_INTERRUPT_STATUS = 0x13
REG_RESULT_RANGE_STATUS = 0x14
RANGING_TIMEOUT_S = 0.5


class VL53L0XSensor(BaseSensor[ToFReading]):
    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(SensorType.TOF, config)
        self._bus: Any = None
        self._i2c_bus = config.get("i2c_bus", 1)
        self._address = config.get("i2c_address", VL53L0X_DEFAULT_ADDRESS)
        self._max_range_mm = config.get("max_range_mm", 1200)
        self._min_range_mm = config.get("min_range_mm", 30)
        self._last_reading: ToFReading | None = None

    def initialize(self) -> None:
        if not self._enabled:
            logger.info("VL53L0X disabled in config")
            return

        if not HAS_SMBUS2:
            logger.warning("Running VL53L0X in mock mode (no smbus2)")
            self._initialized = True
            return

        try:
            self._bus = smbus2.SMBus(self._i2c_bus)
            self._sensor_init()
            self._initialized = True
            logger.info(
                "VL53L0X initialized on I2C bus %d, addr 0x%02X",
                self._i2c_bus,
                self._address,
            )
        except OSError as e:
            logger.error("VL53L0X init failed: %s", e)

    def _sensor_init(self) -> None:
        if self._bus is None:
            return
        self._write_byte(0x80, 0x01)
        self._write_byte(0xFF, 0x01)
        self._write_byte(0x00, 0x00)
        stop1 = self._read_byte(0x91)
        self._write_byte(0x91, stop1)
        self._write_byte(0x00, 0x01)
        self._write_byte(0xFF, 0x00)
        self._write_byte(0x80, 0x00)
        self._write_byte(REG_SYSTEM_INTERRUPT_CONFIG_GPIO, 0x04)

    def _write_byte(self, register: int, value: int) -> None:
        if self._bus is not None:
            self._bus.write_byte_data(self._address, register, value)

    def _read_byte(self, register: int) -> int:
        if self._bus is not None:
            return self._bus.read_byte_data(self._address, register)
        return 0

    def read(self) -> ToFReading:
        if not self._initialized or not self._enabled:
            return self._mock_reading()

        if not HAS_SMBUS2 or self._bus is None:
            return self._mock_reading()

        try:
            self._write_byte(REG_SYSRANGE_START, 0x01)
            deadline = time.time() + RANGING_TIMEOUT_S
            while time.time() < deadline:
                status = self._read_byte(REG_RESULT_INTERRUPT_STATUS)
                if status & 0x07:
                    break
                time.sleep(0.001)

            data = self._bus.read_i2c_block_data(
                self._address, REG_RESULT_RANGE_STATUS, 16
            )
            distance_mm = (data[10] << 8) | data[11]
            signal_rate = (data[6] << 8) | data[7]
            range_status = data[0] >> 3

            self._write_byte(REG_SYSTEM_INTERRUPT_CLEAR, 0x01)

            in_range = self._min_range_mm <= distance_mm <= self._max_range_mm
            confidence = min(signal_rate / 200.0, 1.0) if in_range else 0.0
            if range_status != 0:
                confidence *= 0.5

            reading = ToFReading(
                distance_mm=float(distance_mm),
                signal_rate=float(signal_rate),
                range_status=range_status,
                in_range=in_range,
                confidence=confidence,
                timestamp=time.time(),
            )
            self._last_reading = reading
            return reading

        except OSError as e:
            logger.error("VL53L0X read failed: %s", e)
            return self._last_reading or self._mock_reading()

    def _mock_reading(self) -> ToFReading:
        return ToFReading(
            distance_mm=0.0,
            signal_rate=0.0,
            range_status=0,
            in_range=False,
            confidence=0.0,
            timestamp=time.time(),
        )

    def shutdown(self) -> None:
        if self._bus is not None:
            self._bus.close()
        self._initialized = False
        logger.info("VL53L0X sensor shut down")
