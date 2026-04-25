from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


@pytest.fixture
def mock_config():
    return {
        "system": {"decision_cycle_seconds": 5, "fail_safe_mode": "fixed_timer"},
        "camera": {"enabled": True, "resolution": [640, 480], "fps": 5, "model_path": "yolov8n.pt"},
        "rcwl0516": {"enabled": True, "gpio_pin": 4},
        "lidar": {"enabled": True, "port": "/dev/ttyUSB0", "baudrate": 128000},
        "tof": {"enabled": True, "i2c_bus": 1, "i2c_address": 0x29},
        "dht": {"enabled": True, "gpio_pin": 18},
        "air_quality": {"enabled": True, "gpio_pin": 24},
        "gpio": {"traffic_lights": {}},
    }
