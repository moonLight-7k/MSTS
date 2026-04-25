---

# 📄 `prd.md` (v1 — POC-Focused, Buildable)

```md id="poc_prd_v1"
# Smart Adaptive Traffic Monitoring System (POC)

## 1. Overview
A proof-of-concept intelligent traffic monitoring system using Raspberry Pi 5 with multi-sensor fusion (camera + microwave motion sensor + 2D LiDAR + ToF rangefinder + environmental sensors) to detect vehicles and dynamically control traffic signals in near real-time.

---

## 2. Scope (IMPORTANT)

### In Scope (POC)

- Single intersection (2-way)
- 1 wide-angle camera (covering 1–4 lanes)
- RCWL-0516 microwave motion sensor (vehicle presence)
- 2D LiDAR (object detection fallback)
- VL53L0X ToF rangefinder (proximity measurement)
- DHT22 temp/humidity (environmental monitoring)
- MQ-135 gas sensor (air quality monitoring)
- Vehicle detection using pretrained models
- Basic tracking (SORT / DeepSORT)
- Rule-based + hybrid decision system
- Prototype traffic light control (relay / LEDs)
- Local processing only (Pi 5)

### Out of Scope (for now)

- Multi-intersection coordination
- Fully trained ML decision models
- Cloud-heavy architecture
- Perfect accuracy in all weather

---

## 3. Hardware

### Core

- Raspberry Pi 5 (16GB)

### Sensors

- Wide-angle Camera (RGB / NoIR)
- RCWL-0516 Microwave Motion Sensor
- 360° 2D LiDAR (YDLidar X4)
- VL53L0X ToF Laser Rangefinder
- DHT22 Temperature/Humidity Sensor
- MQ-135 Air Quality Gas Sensor

### Actuation

- GPIO → Relay Module → Traffic Light (prototype)

### Power

- Fixed power supply (stable 5V system)

---

## 4. System Architecture

Sensors
↓
Preprocessing (sync + filtering)
↓
Detection Layer

- Camera → YOLO (vehicles)
- RCWL-0516 → presence detection
- LiDAR → object clusters
- VL53L0X → proximity distance
- DHT22 → environmental conditions
- MQ-135 → air quality level
  ↓
  Tracking Layer
- SORT / DeepSORT
  ↓
  Sensor Fusion Layer
- Confidence scoring
- Redundancy handling
  ↓
  Decision Engine
- Rule-based + weighted hybrid
  ↓
  Control Layer
- Traffic signal via GPIO
  ↓
  Logging
- Local storage (for analysis)

```

---

## 5. Core Functional Modules

### 5.1 Vehicle Detection (Camera)

* Model: YOLO (nano/small)
* Detect:

  * Car
  * Bike
  * Truck
  * Bus
* Output:

  * Bounding boxes
  * Confidence score

---

### 5.2 Motion Detection (RCWL-0516)

* Detect:
  * Object presence (digital HIGH/LOW)
* Use:
  * Validate camera detection
  * Detect in low visibility (microwave penetrates walls/glass)
* Interface: GPIO digital input

---

### 5.3 LiDAR Processing

* Generate:

  * Point cloud (2D)
  * Object clusters
* Use:

  * Backup detection
  * Improve spatial awareness

---

### 5.4 Tracking

* Algorithm: SORT / DeepSORT
* Purpose:

  * Avoid duplicate counts
  * Estimate movement
  * Track per-lane flow

---

### 5.5 Sensor Fusion

#### Strategy (POC-level)

* Assign confidence:

  * Camera → high in clear conditions
  * Radar → high in fog/dust
  * LiDAR → spatial validation

#### Fusion Logic

```

final_confidence = weighted(camera, radar, lidar)

if camera strong:
trust camera
elif radar strong:
trust radar
else:
fallback lidar

```

---

### 5.6 Decision Engine (Hybrid)

#### Inputs:

* Vehicle count per lane
* Queue length
* Detection confidence
* Estimated wait time

#### Output:

* Signal timing per lane

#### Logic:

```

score = (vehicle*count * 0.5) +
(waiting*time * 0.3) +
(queue_length \* 0.2)

select lane with highest score

```

---

### 5.7 Traffic Control

* GPIO → Relay
* States:

  * Green
  * Yellow
  * Red

#### Constraints:

* Minimum green time
* Maximum wait time
* Safety delay between switches

---

### 5.8 Fail-safe System

#### Conditions:

* Sensor failure
* Model crash
* No server ping

#### Action:

* Switch to fixed timer mode

---

### 5.9 Logging

Store:

* Vehicle count per cycle
* Decision taken
* Sensor confidence
* Errors

---

## 6. Performance Targets (POC)

* Detection latency: < 1 sec
* FPS target: 5–10 FPS
* Detection accuracy: ~75–85%
* System uptime: stable for demo

---

## 7. Risks (Real ones, not textbook)

* Pi 5 overload (very likely)
* YOLO lag without accelerator
* Sensor sync issues
* False positives (LiDAR clusters)
* Real-world mounting problems

---

## 8. Future (Post-POC)

* Add Coral TPU
* Replace rule-based with RL
* Multi-node coordination
* Cloud dashboard
* Better dataset training

```

---

# ⚠️ Brutal Reality Check

- **Pi 5 alone + YOLO + LiDAR + Radar = borderline overload**
- You _will_ need to:
  - reduce FPS
  - use lightweight models
  - optimize pipeline

---

# 🔥 Round 2 Questions (now deeper, no fluff)

Answer these properly — this decides if your system actually works or just looks good on paper.

---

## 1. Camera Processing Strategy

Are you:

- A: running full-frame detection
- B: cropping lanes (ROI-based detection)

👉 If you say A → you’ll hit performance limits.

---

## 2. Lane Mapping

How are you defining lanes?

- Hardcoded polygons?
- Dynamic detection?

---

## 3. LiDAR usage (be precise)

What exactly will LiDAR output in your system?

- A: just presence
- B: clustering vehicles
- C: lane-wise mapping

---

## 4. Radar integration

How will radar map to lanes?

Because radar gives:

- distance + angle  
  NOT lane directly

---

## 5. Sensor Sync

How are you syncing:

- camera frames
- radar data
- lidar scans

Time-based or event-based?

---

## 6. Decision Cycle

How often will decisions run?

- every frame
- every 1 sec
- every 5 sec

---

## 7. Minimum Green Constraint

What’s your:

- minimum green time?
- max wait time?

(You can’t skip this in real traffic)

---

## 8. Tracking Scope

Are you tracking:

- per lane
- or global scene

---

## 9. Failure Detection

How do you detect failure?

- model crash?
- zero detections?
- sensor timeout?

---

## 10. Deployment Height & Angle

Where is the camera mounted?

- pole height?
- angle?

This directly affects detection accuracy.

---

Answer these.  
Then I’ll:

- lock PRD v2 (final)
- give you **actual folder structure + code modules**
- and a **step-by-step build plan (no guesswork)**

```

```
