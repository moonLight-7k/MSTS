# MSTS — Smart Adaptive Traffic Monitoring System

A proof-of-concept intelligent traffic monitoring system built on **Raspberry Pi 5** using multi-sensor fusion to detect vehicles and dynamically control traffic signals in near real-time.

## How It Works

```
Camera / RCWL-0516 / LiDAR / VL53L0X / DHT22 / MQ-135
                    ↓
          Detection (YOLOv8n)
                    ↓
          Tracking (SORT)
                    ↓
          Sensor Fusion (weighted confidence)
                    ↓
          Decision Engine (rule-based hybrid)
                    ↓
          Traffic Light Control (GPIO relays)
                    ↓
          Logging (SQLite + CSV)
```

## Hardware

| Component | Interface | Details |
|---|---|---|
| Compute | — | Raspberry Pi 5 (16GB) |
| Camera | CSI | Pi Camera Module 3 Wide (1920×1080, ROI-based) |
| LiDAR | USB Serial | YDLidar X4 (`/dev/ttyUSB0`, 128000 baud) |
| Motion | GPIO 4 | RCWL-0516 microwave radar (presence detection) |
| ToF Distance | I2C (0x29) | VL53L0X laser rangefinder (30mm–1200mm) |
| Temp/Humidity | GPIO 18 | DHT22 (one-wire protocol) |
| Air Quality | GPIO 24 | MQ-135 gas sensor (digital threshold) |
| Actuation | GPIO | Relay → prototype traffic lights |

### GPIO Pin Map (2-Way Intersection)

#### Traffic Lights
| Road | Red | Yellow | Green |
|---|---|---|---|
| North | 17 | 27 | 22 |
| South | 5 | 6 | 13 |

#### Sensors
| Sensor | Pin | Notes |
|---|---|---|
| RCWL-0516 OUT | GPIO 4 | Digital input |
| VL53L0X SDA | GPIO 2 | I2C bus 1 |
| VL53L0X SCL | GPIO 3 | I2C bus 1 |
| DHT22 DATA | GPIO 18 | 10kΩ pull-up to 3.3V |
| MQ-135 DO | GPIO 24 | Digital output |

#### No Pin Conflicts
All used GPIOs: `2, 3, 4, 5, 6, 13, 17, 18, 22, 24, 27`

## Software Stack

- **Python 3.11+** (`pyproject.toml`, `src` layout)
- **YOLOv8n** (ultralytics) — vehicle detection
- **SORT** tracker (filterpy Kalman + scipy Hungarian)
- **scipy** — hierarchical clustering for LiDAR point clouds
- **Pydantic v2** — config validation
- **SQLite + CSV** — data logging
- **Rich** — console output

## Project Structure

```
MSTS/
├── config/
│   ├── default.yaml          # Main configuration
│   ├── lanes.yaml            # ROI polygons per road
│   └── hardware.yaml         # Hardware register mappings
├── data/
│   ├── models/               # YOLOv8n weights
│   └── logs/                 # Runtime logs
├── docs/
│   ├── PRD.md
│   └── PROJECT_STRUCTURE.md
├── scripts/
│   ├── install_deps.sh       # Dependency installer
│   └── calibrate.py          # Sensor calibration
├── src/msts/
│   ├── main.py               # CLI entry point + pipeline
│   ├── sensors/              # Camera, RCWL-0516, LiDAR, VL53L0X, DHT22, MQ-135
│   ├── detection/            # YOLO detection + SORT tracking
│   ├── fusion/               # Multi-sensor fusion engine
│   ├── decision/             # Signal timing decision logic
│   ├── control/              # GPIO traffic light control
│   ├── models/               # Pydantic/dataclass data models
│   └── utils/                # Config, logging, helpers
└── tests/                    # Unit tests per module
```

## Quick Start

### Install

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

For Raspberry Pi hardware support:

```bash
bash scripts/install_deps.sh
source .venv/bin/activate
pip install -e ".[rpi]"
sudo usermod -a -G i2c,gpio,dialout,video "$(whoami)"
# Log out and back in for group changes
```

### Run

Run with the default config:

```bash
source .venv/bin/activate
msts --config-dir config
```

Run directly as a module:

```bash
source .venv/bin/activate
python -m msts.main --config-dir config
```

Run with a recorded video instead of the live camera:

```bash
source .venv/bin/activate
msts --config-dir config --video path/to/traffic.mp4
```

Run in mock mode on a development machine:

```bash
source .venv/bin/activate
msts --config-dir config --log-level DEBUG
```

If Raspberry Pi camera or GPIO libraries are unavailable, the app logs warnings and uses mock sensor behavior where supported.

### Calibrate Sensors

```bash
source .venv/bin/activate
python scripts/calibrate.py
```

## Testing

```bash
source .venv/bin/activate
pytest
```

## Linting

```bash
source .venv/bin/activate
ruff check .
```

## Traffic Control

The system manages a **2-way intersection** with configurable phases:

| Parameter | Value |
|---|---|
| Min green time | 10s |
| Max wait time | 120s |
| Yellow time | 3s |
| Safety delay | 2s |
| Decision cycle | 5s |
| Fail-safe | Fixed timer fallback |

## Sensor Fusion Weights

| Sensor | Weight |
|---|---|
| Camera | 0.5 |
| Radar (RCWL-0516) | 0.3 |
| LiDAR | 0.2 |

## Decision Scoring

```
score = (vehicle_count × 0.5) + (waiting_time × 0.3) + (queue_length × 0.2)
```

The road with the highest score gets the green signal.

## License

MIT
