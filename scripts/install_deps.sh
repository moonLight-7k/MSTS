#!/usr/bin/env bash
set -euo pipefail

echo "=== MSTS Dependency Installer ==="

if [ "$(uname -m)" = "aarch64" ] || [ "$(uname -m)" = "armv7l" ]; then
    echo "Detected ARM platform (Raspberry Pi)"
    IS_PI=1
else
    echo "Detected non-ARM platform (development mode)"
    IS_PI=0
fi

sudo apt-get update

sudo apt-get install -y \
    python3-dev python3-pip python3-venv \
    libgl1-mesa-dev libglib2.0-0 \
    i2c-tools \
    || true

if [ "$IS_PI" = "1" ]; then
    echo "Installing Raspberry Pi specific packages..."
    sudo apt-get install -y \
        libcamera-apps \
        python3-picamera2 \
        libopenjp2-7-dev libtiff5-dev \
        || true

    sudo raspi-config nonint do_i2c 0 2>/dev/null || true
    sudo raspi-config nonint do_serial 0 2>/dev/null || true
    sudo usermod -a -G i2c,gpio,dialout "$(whoami)" 2>/dev/null || true
fi

python3 -m venv .venv
source .venv/bin/activate

pip install --upgrade pip setuptools wheel

if [ "$IS_PI" = "1" ]; then
    echo "Installing PyTorch for ARM..."
    pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu 2>/dev/null || \
        pip install torch torchvision
else
    pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu 2>/dev/null || \
        pip install torch torchvision
fi

pip install -e ".[dev]"

echo ""
echo "=== Downloading YOLOv8n model ==="
python3 -c "from ultralytics import YOLO; YOLO('yolov8n.pt')" 2>/dev/null || true
mkdir -p data/models
if [ -f "yolov8n.pt" ]; then
    mv yolov8n.pt data/models/
fi

echo ""
echo "=== Setup complete ==="
echo "Activate:  source .venv/bin/activate"
echo "Run tests: pytest"
echo "Start:     msts --config-dir config"
