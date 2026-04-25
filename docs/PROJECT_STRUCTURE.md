# File Structure for Traffic System

traffic-system/
│
├── sensors/
│ ├── camera.py
│ ├── radar.py
│ ├── lidar.py
│
├── detection/
│ ├── yolo.py
│ ├── tracker.py
│
├── fusion/
│ ├── fusion_engine.py
│
├── decision/
│ ├── logic.py
│
├── control/
│ ├── traffic_light.py
│
├── utils/
│ ├── config.py
│ ├── logger.py
│
├── main.py

# Runtime Flow

capture_frame()
↓
detect_vehicles()
↓
track_objects()
↓
read_radar_lidar()
↓
fuse_data()
↓
make_decision()
↓
control_traffic()
↓
log_data()

NOTE: Will add Redis (if scaling)
MQTT (for multi-node later)
