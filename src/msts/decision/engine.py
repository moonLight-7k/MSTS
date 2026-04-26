from __future__ import annotations

import logging
import time
from collections import defaultdict
from typing import Any

from msts.models.types import (
    FusedDetection,
    LaneState,
    TrafficDecision,
    TrafficPhase,
    VehicleTrack,
)

logger = logging.getLogger(__name__)


class DecisionEngine:
    def __init__(self, config: dict[str, Any]) -> None:
        self._weights = config.get("weights", {
            "vehicle_count": 0.5,
            "waiting_time": 0.3,
            "queue_length": 0.2,
        })
        self._phases = config.get("phases", [
            {"name": "north_south", "roads": ["north", "south"]},
            {"name": "east_west", "roads": ["east", "west"]},
        ])
        if not self._phases:
            raise ValueError("At least one traffic phase is required")

        self._min_green = config.get("min_green_seconds", 10)
        self._max_wait = config.get("max_wait_seconds", 120)
        self._yellow_seconds = config.get("yellow_seconds", 3)
        self._safety_delay = config.get("safety_delay_seconds", 2)

        self._current_phase_idx = 0
        self._phase_start_time = time.time()
        self._road_last_green: dict[str, float] = defaultdict(float)
        self._fallback_mode = False
        self._fallback_successes = 0
        self._recovery_threshold = config.get("recovery_threshold", 5)

    def decide(self, fused: FusedDetection) -> TrafficDecision:
        if self._fallback_mode:
            self._fallback_successes += 1
            if self._fallback_successes >= self._recovery_threshold:
                self.disable_fallback()
                self._fallback_successes = 0
            else:
                return self._fixed_timer_decision(fused)

        elapsed = time.time() - self._phase_start_time
        if elapsed < self._min_green:
            return self._continue_current_phase(fused)

        lane_states = self._compute_lane_states(fused)
        scores = self._score_roads(lane_states)
        best_phase, best_duration = self._select_phase(scores)
        phases = self._build_phases(best_phase, best_duration)
        scene_desc = self._describe_scene(fused, lane_states)

        for road in best_phase["roads"]:
            self._road_last_green[road] = time.time()
        self._current_phase_idx = self._phases.index(best_phase)
        self._phase_start_time = time.time()

        return TrafficDecision(
            active_phase=best_phase["name"],
            phases=phases,
            green_road="+".join(best_phase["roads"]),
            green_duration_s=best_duration,
            scores=scores,
            timestamp=time.time(),
            fallback=False,
            scene_description=scene_desc,
        )

    def _compute_lane_states(self, fused: FusedDetection) -> dict[str, LaneState]:
        states: dict[str, LaneState] = {}
        road_counts: dict[str, list[VehicleTrack]] = defaultdict(list)

        for track in fused.tracks:
            lane = track.lane or "unknown"
            road = lane.split("_")[0] if "_" in lane else "unknown"
            road_counts[road].append(track)

        active_roads: set[str] = set()
        for phase in self._phases:
            active_roads.update(phase["roads"])

        for road in active_roads:
            tracks = road_counts.get(road, [])
            states[road] = LaneState(
                lane_name=road,
                road=road,
                vehicle_count=len(tracks),
                queue_length=len([t for t in tracks if t.confidence > 0.5]),
                avg_waiting_time_s=time.time() - self._road_last_green.get(road, 0.0),
                tracks=tracks,
            )
        return states

    def _score_roads(self, states: dict[str, LaneState]) -> dict[str, float]:
        scores: dict[str, float] = {}
        for name, state in states.items():
            score = (
                state.vehicle_count * self._weights["vehicle_count"]
                + min(state.avg_waiting_time_s / self._max_wait, 1.0)
                * self._weights["waiting_time"]
                + state.queue_length * self._weights["queue_length"]
            )
            scores[name] = score
        return scores

    def _select_phase(
        self, scores: dict[str, float]
    ) -> tuple[dict[str, Any], float]:
        best_phase = self._phases[0]
        best_score = -1.0

        for phase in self._phases:
            phase_score = sum(
                scores.get(road, 0.0) for road in phase["roads"]
            )
            if phase_score > best_score:
                best_score = phase_score
                best_phase = phase

        green_duration = max(
            self._min_green,
            min(best_score * 5, self._max_wait),
        )

        return best_phase, green_duration

    def _build_phases(
        self, active_phase: dict[str, Any], duration: float
    ) -> list[TrafficPhase]:
        from msts.models.types import LightState

        phases: list[TrafficPhase] = []
        for phase_cfg in self._phases:
            is_active = phase_cfg["name"] == active_phase["name"]
            phases.append(
                TrafficPhase(
                    name=phase_cfg["name"],
                    roads=phase_cfg["roads"],
                    light_state=LightState.GREEN if is_active else LightState.RED,
                    remaining_seconds=duration if is_active else 0.0,
                )
            )
        return phases

    def _fixed_timer_decision(self, fused: FusedDetection | None = None) -> TrafficDecision:
        from msts.models.types import LightState

        phase = self._phases[self._current_phase_idx % len(self._phases)]
        duration = self._min_green
        scene_desc = self._describe_scene(fused) if fused else "Fallback mode — no fused data"

        phases = []
        for phase_cfg in self._phases:
            is_active = phase_cfg["name"] == phase["name"]
            phases.append(
                TrafficPhase(
                    name=phase_cfg["name"],
                    roads=phase_cfg["roads"],
                    light_state=LightState.GREEN if is_active else LightState.RED,
                    remaining_seconds=duration if is_active else 0.0,
                )
            )

        self._current_phase_idx = (self._current_phase_idx + 1) % len(self._phases)

        for road in phase["roads"]:
            self._road_last_green[road] = time.time()

        return TrafficDecision(
            active_phase=phase["name"],
            phases=phases,
            green_road="+".join(phase["roads"]),
            green_duration_s=duration,
            timestamp=time.time(),
            fallback=True,
            scene_description=scene_desc,
        )

    def _continue_current_phase(self, fused: FusedDetection) -> TrafficDecision:
        from msts.models.types import LightState

        phase = self._phases[self._current_phase_idx % len(self._phases)]
        remaining = self._min_green - (time.time() - self._phase_start_time)
        scene_desc = self._describe_scene(fused)

        phases = []
        for phase_cfg in self._phases:
            is_active = phase_cfg["name"] == phase["name"]
            phases.append(
                TrafficPhase(
                    name=phase_cfg["name"],
                    roads=phase_cfg["roads"],
                    light_state=LightState.GREEN if is_active else LightState.RED,
                    remaining_seconds=max(remaining, 0) if is_active else 0.0,
                )
            )

        return TrafficDecision(
            active_phase=phase["name"],
            phases=phases,
            green_road="+".join(phase["roads"]),
            green_duration_s=max(remaining, 0),
            scores={},
            timestamp=time.time(),
            fallback=False,
            scene_description=scene_desc,
        )

    def enable_fallback(self) -> None:
        logger.warning("Decision engine entering FALLBACK (fixed timer) mode")
        self._fallback_mode = True

    def disable_fallback(self) -> None:
        logger.info("Decision engine exiting fallback mode")
        self._fallback_mode = False
        self._fallback_successes = 0

    @property
    def is_fallback(self) -> bool:
        return self._fallback_mode

    def _describe_scene(
        self, fused: FusedDetection, lane_states: dict[str, LaneState] | None = None
    ) -> str:
        from collections import Counter

        parts: list[str] = []
        vehicle_counts: Counter[str] = Counter()
        for track in fused.tracks:
            cls_name = track.vehicle_class.value if track.vehicle_class else "unknown"
            vehicle_counts[cls_name] += 1

        total = sum(vehicle_counts.values())
        if total == 0:
            parts.append("No vehicles detected")
        else:
            breakdown = ", ".join(
                f"{count} {cls}" + ("s" if count > 1 else "")
                for cls, count in sorted(vehicle_counts.items())
            )
            parts.append(f"{total} vehicle(s) detected: {breakdown}")

        special = [cls for cls in vehicle_counts if cls in ("bus", "truck")]
        if special:
            parts.append(f"Heavy vehicle(s) present: {', '.join(special)}")

        if lane_states:
            road_summaries: list[str] = []
            for road, state in sorted(lane_states.items()):
                road_vehicles: Counter[str] = Counter()
                for t in state.tracks:
                    vcls = t.vehicle_class.value if t.vehicle_class else "unknown"
                    road_vehicles[vcls] += 1
                road_breakdown = ", ".join(
                    f"{c} {v}" for v, c in sorted(road_vehicles.items())
                ) if road_vehicles else "no vehicles"
                road_summaries.append(
                    f"{road}: {state.vehicle_count} vehicle(s) ({road_breakdown}), "
                    f"queue={state.queue_length}"
                )
            parts.append("Roads: " + "; ".join(road_summaries))

        return ". ".join(parts)
