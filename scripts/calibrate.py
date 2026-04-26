#!/usr/bin/env python3
"""Lane calibration helper — captures a frame and lets you click ROI polygons."""

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

try:
    from picamera2 import Picamera2
except ImportError:
    Picamera2 = None

POINTS_PER_LANE = 4
lanes_data: dict[str, list] = {}
current_lane = ""
current_points: list[tuple[int, int]] = []


def on_mouse(event, x, y, flags, param):
    global current_points
    if event == cv2.EVENT_LBUTTONDOWN:
        current_points.append((x, y))
        cv2.circle(param, (x, y), 5, (0, 255, 0), -1)
        cv2.imshow("Calibrate", param)


def capture_frame(resolution, use_pi):
    if use_pi and Picamera2:
        picam = Picamera2()
        cfg = picam.create_still_configuration(main={"size": tuple(resolution)})
        picam.configure(cfg)
        picam.start()
        import time; time.sleep(1)
        frame = picam.capture_array()
        picam.stop()
        return frame
    else:
        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, resolution[0])
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, resolution[1])
        ret, frame = cap.read()
        cap.release()
        if not ret:
            print("ERROR: Could not capture frame")
            sys.exit(1)
        return frame


def main():
    global current_points

    parser = argparse.ArgumentParser(description="Lane ROI calibrator")
    parser.add_argument("--resolution", default="1920x1080")
    parser.add_argument("--output", default="config/lanes.yaml")
    parser.add_argument("--image", default=None, help="Use image file instead of camera")
    args = parser.parse_args()

    res = [int(x) for x in args.resolution.split("x")]

    if args.image:
        frame = cv2.imread(args.image)
    else:
        frame = capture_frame(res, Picamera2 is not None)

    if frame is None:
        print("ERROR: No frame")
        sys.exit(1)

    print("=== Lane ROI Calibrator ===")
    print("For each road direction, click 4 polygon corners.")
    print("Press 'n' to move to next lane, 'q' to finish and save.")
    print()

    roads = ["north", "south", "east", "west"]
    road_idx = 0

    display = frame.copy()
    cv2.namedWindow("Calibrate", cv2.WINDOW_NORMAL)
    cv2.setMouseCallback("Calibrate", on_mouse, display)

    while True:
        cv2.imshow("Calibrate", display)
        key = cv2.waitKey(1) & 0xFF

        if key == ord("q"):
            break
        elif key == ord("n") and road_idx < len(roads):
            if current_points:
                road_name = roads[road_idx]
                lanes_data[road_name] = {
                    "lanes": [{
                        "name": f"{road_name}_lane1",
                        "polygon": [list(p) for p in current_points],
                        "direction": "incoming",
                    }]
                }
                print(f"  Saved lane for {road_name}")
            road_idx += 1
            current_points = []
            display = frame.copy()
            if road_idx < len(roads):
                print(f"Now click 4 points for: {roads[road_idx]}")

    cv2.destroyAllWindows()

    if lanes_data:
        import yaml
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        with open(output, "w") as f:
            yaml.dump({"roads": lanes_data}, f, default_flow_style=False)
        print(f"Lane config saved to {args.output}")


if __name__ == "__main__":
    main()
