# File Structure for Traffic System

```
src/msts/
├── main.py                  # CLI entry point + MSTSPipeline
├── sensors/
│   ├── base.py              # BaseSensor ABC (Generic[T])
│   ├── camera.py            # Pi Camera Module 3 (picamera2)
│   ├── rcwl0516.py          # RCWL-0516 microwave motion (GPIO)
│   ├── lidar.py             # YDLidar X4 (USB serial)
│   ├── vl53l0x.py           # VL53L0X ToF distance (I2C)
│   ├── dht22.py             # DHT22 temp/humidity (GPIO)
│   └── mq135.py             # MQ-135 air quality (GPIO)
├── detection/
│   ├── detector.py          # YOLOv8n wrapper
│   └── tracker.py           # SORT + lane assignment
├── fusion/
│   └── fusion_engine.py     # Weighted multi-sensor fusion
├── decision/
│   └── engine.py            # Rule-based hybrid decision
├── control/
│   └── traffic_light.py     # GPIO traffic light controller
├── models/
│   └── types.py             # All Pydantic/dataclass models
└── utils/
    ├── config.py            # YAML + Pydantic config loading
    └── logger.py            # SQLite + CSV data logger
```

# Runtime Flow

```
camera.read()           → frame
detector.detect()       → detections
tracker.update()        → tracks
rcwl.read()             → RadarReading (presence)
lidar.read()            → LidarScan (point cloud)
tof.read()              → ToFReading (distance)
dht.read()              → DHTReading (temp/humidity)
air.read()              → AirQualityReading (gas)
fusion.fuse()           → FusedDetection
decision.decide()       → TrafficDecision
controller.apply()      → GPIO relay states
logger.log_decision()   → SQLite + CSV
```

# Sensor Data Flow

```
Camera ──→ YOLOv8n ──→ BoundingBox + VehicleClass
RCWL-0516 ──→ GPIO ──→ presence (bool)
YDLidar X4 ──→ Serial ──→ 360° point cloud
VL53L0X ──→ I2C ──→ distance_mm (30–1200mm)
DHT22 ──→ GPIO one-wire ──→ temperature_c + humidity_pct
MQ-135 ──→ GPIO digital ──→ air quality level
```

# 2-Way Intersection Layout

```
         North
    ┌─────────────┐
    │  R  Y  G    │ ← GPIO 17, 27, 22
    │             │
    │  ←incoming  │
    │  outgoing→  │
    │             │
    │  R  Y  G    │ ← GPIO 5, 6, 13
    └─────────────┘
         South
```

# Phase Configuration

Single phase: north_south
- Both roads green together
- Red when opposing phase active
- Min green: 10s, max wait: 120s, yellow: 3s

# Fail-Safe

3 consecutive cycle failures → fixed timer mode
5 successful cycles → auto-recovery to adaptive mode
