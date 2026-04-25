from __future__ import annotations

import logging
import time
from typing import Any

import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage

from msts.models.types import (
    Detection,
    FusedDetection,
    LidarPoint,
    LidarScan,
    RadarReading,
    SensorType,
    VehicleTrack,
)

logger = logging.getLogger(__name__)


class FusionEngine:
    def __init__(self, config: dict[str, Any]) -> None:
        self._weights: dict[SensorType, float] = {
            SensorType(k): v
            for k, v in config.get("weights", {
                "camera": 0.5,
                "radar": 0.3,
                "lidar": 0.2,
            }).items()
        }
        self._min_confidence = config.get("min_confidence", 0.3)
        self._cluster_distance_threshold = config.get("cluster_distance_m", 0.5)

    def fuse(
        self,
        camera_detections: list[Detection],
        tracks: list[VehicleTrack],
        radar_reading: RadarReading,
        lidar_scan: LidarScan,
    ) -> FusedDetection:
        all_detections = list(camera_detections)
        fused_confidence = self._compute_fused_confidence(
            camera_detections, radar_reading, lidar_scan
        )

        lidar_clusters = self._cluster_lidar(lidar_scan)
        if lidar_clusters:
            for cluster in lidar_clusters:
                det = self._lidar_cluster_to_detection(cluster)
                if det is not None:
                    all_detections.append(det)

        if radar_reading.presence and radar_reading.confidence > self._min_confidence:
            all_detections.append(
                Detection(
                    bbox=None,
                    confidence=radar_reading.confidence * self._weights[SensorType.RADAR],
                    vehicle_class=None,
                    sensor_type=SensorType.RADAR,
                    timestamp=time.time(),
                )
            )

        return FusedDetection(
            detections=all_detections,
            tracks=tracks,
            final_confidence=fused_confidence,
            source_weights=dict(self._weights),
            timestamp=time.time(),
        )

    def _compute_fused_confidence(
        self,
        camera_detections: list[Detection],
        radar: RadarReading,
        lidar: LidarScan,
    ) -> float:
        cam_conf = max((d.confidence for d in camera_detections), default=0.0)
        radar_conf = radar.confidence if radar.presence else 0.0
        lidar_conf = min(len(lidar.points) / 100.0, 1.0)

        w = self._weights
        fused = (
            cam_conf * w.get(SensorType.CAMERA, 0.5)
            + radar_conf * w.get(SensorType.RADAR, 0.3)
            + lidar_conf * w.get(SensorType.LIDAR, 0.2)
        )
        return min(fused, 1.0)

    def _cluster_lidar(self, scan: LidarScan) -> list[list[LidarPoint]]:
        if len(scan.points) < 3:
            return []

        pts = np.array([[p.distance_m * np.cos(np.radians(p.angle_deg)),
                         p.distance_m * np.sin(np.radians(p.angle_deg))]
                        for p in scan.points])

        if len(pts) < 3:
            return []

        z_link = linkage(pts, method="single")
        labels = fcluster(z_link, t=self._cluster_distance_threshold, criterion="distance")

        clusters: list[list[LidarPoint]] = []
        for label in set(labels):
            cluster_points = [
                scan.points[i] for i in range(len(labels)) if labels[i] == label
            ]
            if len(cluster_points) >= 2:
                clusters.append(cluster_points)
        return clusters

    def _lidar_cluster_to_detection(
        self, cluster: list[LidarPoint]
    ) -> Detection | None:
        avg_dist = np.mean([p.distance_m for p in cluster])

        if avg_dist <= 0:
            return None

        return Detection(
            bbox=None,
            confidence=min(len(cluster) / 10.0, 0.9)
            * self._weights.get(SensorType.LIDAR, 0.2),
            vehicle_class=None,
            sensor_type=SensorType.LIDAR,
            timestamp=time.time(),
        )
