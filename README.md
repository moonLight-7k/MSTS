# MSTS — Smart Adaptive Traffic Monitoring System

A proof-of-concept intelligent traffic monitoring system built on **Raspberry Pi 5** using multi-sensor fusion to detect vehicles and dynamically control traffic signals in near real-time.

## How It Works

```
Camera / Radar / LiDAR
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

| Component | Details |
|---|---|
| Compute | Raspberry Pi 5 (16GB) |
| Camera | Pi Camera Module 3 Wide (1920×1080, ROI-based) |
| LiDAR | YDLidar X4 (serial `/dev/ttyUSB0`, 128000 baud) |
| Radar | 24GHz mmWave via I2C (bus 1, addr `0x08`) |
| Actuation | GPIO relay → prototype traffic lights |

### GPIO Pin Map

| Road | Red | Yellow | Green |
|---|---|---|---|
| North | 17 | 27 | 22 |
| South | 5 | 6 | 13 |
| East | 23 | 24 | 25 |
| West | 12 | 16 | 20 |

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
│   ├── main.py               # CLI entry point
│   ├── sensors/              # Camera, radar, LiDAR drivers
│   ├── detection/            # YOLO detection + SORT tracking
│   ├── fusion/               # Multi-sensor fusion engine
│   ├── decision/             # Signal timing decision logic
│   ├── control/              # GPIO traffic light control
│   ├── models/               # Data models
│   └── utils/                # Config, logging, helpers
└── tests/                    # Unit tests per module
```

## Quick Start

### Install

```bash
bash scripts/install_deps.sh
```

This sets up a virtual environment, installs dependencies (including Pi-specific packages on ARM), and downloads the YOLOv8n model.

### Run

```bash
source .venv/bin/activate
msts --config-dir config
```

### Calibrate Sensors

```bash
python scripts/calibrate.py
```

## Testing

```bash
pytest
```

## Linting

```bash
ruff check src/
```

## Traffic Control

The system manages a **4-way intersection** with 2 phases:

- **Phase 1**: North ↔ South
- **Phase 2**: East ↔ West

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
| Radar | 0.3 |
| LiDAR | 0.2 |

## Decision Scoring

```
score = (vehicle_count × 0.5) + (waiting_time × 0.3) + (queue_length × 0.2)
```

The lane with the highest score gets the green signal.

## License

MIT
