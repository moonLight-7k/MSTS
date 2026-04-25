from __future__ import annotations

import logging

import numpy as np
from filterpy.kalman import KalmanFilter
from scipy.optimize import linear_sum_assignment

from msts.models.types import BoundingBox, Detection, VehicleTrack

logger = logging.getLogger(__name__)


def _bbox_to_z(bbox: BoundingBox) -> np.ndarray:
    w, h = bbox.width, bbox.height
    cx, cy = bbox.center
    s = w * h
    r = w / max(h, 1e-6)
    return np.array([cx, cy, s, r]).reshape((4, 1))


def _z_to_bbox(z: np.ndarray) -> BoundingBox:
    cx, cy, s, r = z.flatten()
    s = max(s, 0)
    w = np.sqrt(s * max(r, 0) * s) / max(np.sqrt(max(r, 0)), 1e-6)
    h = s / max(w, 1e-6)
    return BoundingBox(x1=cx - w / 2, y1=cy - h / 2, x2=cx + w / 2, y2=cy + h / 2)


def _point_in_polygon(px: float, py: float, polygon: list[tuple[float, float]]) -> bool:
    n = len(polygon)
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / (yj - yi + 1e-9) + xi):
            inside = not inside
        j = i
    return inside


def assign_lanes(
    tracks: list[VehicleTrack],
    lane_polygons: dict[str, list[tuple[float, float]]],
) -> list[VehicleTrack]:
    for track in tracks:
        if track.bbox is None:
            continue
        cx, cy = track.bbox.center
        for lane_name, polygon in lane_polygons.items():
            if _point_in_polygon(cx, cy, polygon):
                track.lane = lane_name
                break
    return tracks


class KalmanTrack:
    _next_id = 0

    def __init__(self, detection: Detection) -> None:
        self.id = KalmanTrack._next_id
        KalmanTrack._next_id += 1

        self.kf = KalmanFilter(dim_x=7, dim_z=4)
        self.kf.F = np.eye(7)
        self.kf.F[0, 4] = 1
        self.kf.F[1, 5] = 1
        self.kf.F[2, 6] = 1
        self.kf.H = np.zeros((4, 7))
        self.kf.H[:4, :4] = np.eye(4)

        self.kf.R[2:, 2:] *= 10.0
        self.kf.P[4:, 4:] *= 1000.0
        self.kf.P *= 10.0
        self.kf.Q[4:, 4:] *= 0.01

        self.kf.x[:4] = _bbox_to_z(detection.bbox)
        self.vehicle_class = detection.vehicle_class
        self.confidence = detection.confidence
        self.age = 0
        self.hits = 1
        self.hit_streak = 1
        self.time_since_update = 0
        self.lane: str | None = None

    def predict(self) -> BoundingBox:
        if self.kf.x[6] + self.kf.x[2] <= 0:
            self.kf.x[6] = 0
        self.kf.predict()
        self.age += 1
        if self.time_since_update > 0:
            self.hit_streak = 0
        self.time_since_update += 1
        return _z_to_bbox(self.kf.x[:4].flatten())

    def update(self, detection: Detection) -> None:
        self.kf.update(_bbox_to_z(detection.bbox))
        self.time_since_update = 0
        self.hits += 1
        self.hit_streak += 1
        self.confidence = detection.confidence
        self.vehicle_class = detection.vehicle_class

    @property
    def state(self) -> BoundingBox:
        return _z_to_bbox(self.kf.x[:4].flatten())

    def to_track(self) -> VehicleTrack:
        return VehicleTrack(
            track_id=self.id,
            bbox=self.state,
            vehicle_class=self.vehicle_class,
            confidence=self.confidence,
            age=self.age,
            hits=self.hits,
            lane=self.lane,
        )


def _iou(a: BoundingBox, b: BoundingBox) -> float:
    x1 = max(a.x1, b.x1)
    y1 = max(a.y1, b.y1)
    x2 = min(a.x2, b.x2)
    y2 = min(a.y2, b.y2)

    inter = max(0, x2 - x1) * max(0, y2 - y1)
    area_a = a.area
    area_b = b.area
    union = area_a + area_b - inter
    return inter / max(union, 1e-6)


class SORTTracker:
    def __init__(self, max_age: int = 30, min_hits: int = 3, iou_threshold: float = 0.3):
        self.max_age = max_age
        self.min_hits = min_hits
        self.iou_threshold = iou_threshold
        self.tracks: list[KalmanTrack] = []
        self.frame_count = 0

    def update(self, detections: list[Detection]) -> list[VehicleTrack]:
        self.frame_count += 1

        valid_detections = [d for d in detections if d.bbox is not None]

        predicted = [t.predict() for t in self.tracks]

        if valid_detections and self.tracks:
            matched, unmatched_dets, unmatched_tracks = self._associate(
                valid_detections, predicted
            )

            for det_idx, trk_idx in matched:
                self.tracks[trk_idx].update(valid_detections[det_idx])

            for det_idx in unmatched_dets:
                self.tracks.append(KalmanTrack(valid_detections[det_idx]))

            self.tracks = [
                t for i, t in enumerate(self.tracks)
                if i not in unmatched_tracks or t.time_since_update == 1
            ]
        elif valid_detections:
            for det in valid_detections:
                self.tracks.append(KalmanTrack(det))

        self.tracks = [
            t for t in self.tracks if t.time_since_update <= self.max_age
        ]

        results: list[VehicleTrack] = []
        for t in self.tracks:
            if t.hits >= self.min_hits or self.frame_count <= self.min_hits:
                if t.time_since_update == 0:
                    results.append(t.to_track())
        return results

    def _associate(
        self, detections: list[Detection], predicted: list[BoundingBox]
    ) -> tuple[list[tuple[int, int]], list[int], list[int]]:
        n_dets = len(detections)
        n_trks = len(predicted)

        iou_matrix = np.zeros((n_dets, n_trks))
        for d in range(n_dets):
            for t in range(n_trks):
                iou_matrix[d, t] = _iou(detections[d].bbox, predicted[t])

        row_ind, col_ind = linear_sum_assignment(-iou_matrix)

        matched: list[tuple[int, int]] = []
        unmatched_dets = list(range(n_dets))
        unmatched_tracks = list(range(n_trks))

        for r, c in zip(row_ind, col_ind):
            if iou_matrix[r, c] >= self.iou_threshold:
                matched.append((r, c))
                unmatched_dets.remove(r)
                unmatched_tracks.remove(c)

        return matched, unmatched_dets, unmatched_tracks

    def reset(self) -> None:
        self.tracks.clear()
        self.frame_count = 0
        KalmanTrack._next_id = 0
