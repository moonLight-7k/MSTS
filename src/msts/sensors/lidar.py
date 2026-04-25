from __future__ import annotations

import logging
import struct
import time
from typing import Any

import serial

from msts.models.types import LidarPoint, LidarScan, SensorType
from msts.sensors.base import BaseSensor

logger = logging.getLogger(__name__)

YDLIDAR_X4_HEADER = 0x55AA
POINT_PER_PACKET = 40
FULL_SCAN_TIMEOUT_S = 0.15


class LidarSensor(BaseSensor[LidarScan]):
    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(SensorType.LIDAR, config)
        self._serial: serial.Serial | None = None
        self._port = config.get("port", "/dev/ttyUSB0")
        self._baudrate = config.get("baudrate", 128000)
        self._range_min = config.get("range_min", 0.12)
        self._range_max = config.get("range_max", 10.0)
        self._angle_min = config.get("angle_min", -180.0)
        self._angle_max = config.get("angle_max", 180.0)
        self._scan_id = 0
        self._scanning = False

    def initialize(self) -> None:
        if not self._enabled:
            logger.info("LiDAR disabled in config")
            return

        try:
            self._serial = serial.Serial(
                port=self._port,
                baudrate=self._baudrate,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=1,
            )
            time.sleep(0.5)
            self._serial.flushInput()
            self._send_start_scan()
            self._initialized = True
            logger.info(
                "YDLidar X4 initialized on %s @ %d baud",
                self._port,
                self._baudrate,
            )
        except serial.SerialException as e:
            logger.error("LiDAR serial init failed: %s", e)
            self._initialized = False

    def _send_start_scan(self) -> None:
        if self._serial is None:
            return
        start_cmd = bytes([0xA5, 0x60])
        self._serial.write(start_cmd)
        time.sleep(0.1)
        self._scanning = True

    def _send_stop_scan(self) -> None:
        if self._serial is None:
            return
        stop_cmd = bytes([0xA5, 0x65])
        self._serial.write(stop_cmd)
        time.sleep(0.1)
        self._scanning = False

    def read(self) -> LidarScan:
        if not self._initialized or not self._enabled:
            return LidarScan(timestamp=time.time(), scan_id=self._scan_id)

        if self._serial is None or not self._scanning:
            return LidarScan(timestamp=time.time(), scan_id=self._scan_id)

        points: list[LidarPoint] = []
        try:
            deadline = time.time() + FULL_SCAN_TIMEOUT_S
            while time.time() < deadline:
                header_byte = self._sync_header()
                if header_byte is None:
                    break
                rest = self._serial.read(self._packet_size() - 2)
                if len(rest) < self._packet_size() - 2:
                    break
                packet = header_byte + rest
                packet_points = self._parse_scan_packet(packet)
                points.extend(packet_points)
        except serial.SerialException as e:
            logger.error("LiDAR read failed: %s", e)

        points = [p for p in points if self._angle_min <= p.angle_deg <= self._angle_max]

        self._scan_id += 1
        return LidarScan(
            points=points,
            timestamp=time.time(),
            scan_id=self._scan_id,
        )

    def _sync_header(self) -> bytes | None:
        if self._serial is None:
            return None
        for _ in range(200):
            b = self._serial.read(1)
            if not b:
                return None
            if b[0] == 0x55:
                b2 = self._serial.read(1)
                if not b2:
                    return None
                if b2[0] == 0xAA:
                    return b + b2
        return None

    def _packet_size(self) -> int:
        return 2 + 2 + POINT_PER_PACKET * 3 + 1

    def _parse_scan_packet(self, data: bytes) -> list[LidarPoint]:
        points: list[LidarPoint] = []
        if len(data) < 10:
            return points

        lsb_angle = struct.unpack("<H", data[2:4])[0]
        start_angle = (lsb_angle >> 1) / 64.0

        for i in range(POINT_PER_PACKET):
            offset = 4 + i * 3
            if offset + 3 > len(data):
                break

            distance_raw = struct.unpack("<H", data[offset : offset + 2])[0]
            distance_m = distance_raw / 4.0

            angle_step = 360.0 / POINT_PER_PACKET
            angle = start_angle + (i + 1) * angle_step

            if self._range_min <= distance_m <= self._range_max:
                points.append(
                    LidarPoint(
                        angle_deg=angle % 360,
                        distance_m=distance_m,
                    )
                )

        return points

    def shutdown(self) -> None:
        self._send_stop_scan()
        if self._serial is not None:
            self._serial.close()
        self._initialized = False
        logger.info("LiDAR sensor shut down")
