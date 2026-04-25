from __future__ import annotations

import logging
import time
from typing import Any

from msts.models.types import LightState, TrafficDecision

logger = logging.getLogger(__name__)

try:
    from gpiozero import LED

    HAS_GPIOZERO = True
except ImportError:
    HAS_GPIOZERO = False
    logger.warning("gpiozero not available — traffic light will run in mock mode")


class TrafficLightController:
    def __init__(self, config: dict[str, Any]) -> None:
        self._lights_config = config.get("traffic_lights", {})
        self._yellow_seconds = config.get("yellow_seconds", 3)
        self._safety_delay = config.get("safety_delay_seconds", 2)
        self._leds: dict[str, dict[str, Any]] = {}
        self._current_states: dict[str, LightState] = {}
        self._initialized = False

    def initialize(self) -> None:
        for road, pins in self._lights_config.items():
            self._current_states[road] = LightState.RED

            if HAS_GPIOZERO:
                self._leds[road] = {
                    "red": LED(pins["red"]),
                    "yellow": LED(pins["yellow"]),
                    "green": LED(pins["green"]),
                }
            else:
                self._leds[road] = {
                    "red": _MockLED("red"),
                    "yellow": _MockLED("yellow"),
                    "green": _MockLED("green"),
                }

        self._all_red()
        self._initialized = True
        logger.info("Traffic light controller initialized (%d roads)", len(self._leds))

    def apply(self, decision: TrafficDecision) -> None:
        if not self._initialized:
            return

        new_green_roads = set()
        for phase in decision.phases:
            if phase.light_state == LightState.GREEN:
                new_green_roads.update(phase.roads)

        currently_green = {
            road for road, state in self._current_states.items()
            if state == LightState.GREEN
        }

        if new_green_roads != currently_green:
            self._transition(new_green_roads, currently_green)
        else:
            logger.debug("Traffic lights: no change, GREEN=%s", new_green_roads)

    def _transition(
        self, new_green: set[str], currently_green: set[str]
    ) -> None:
        roads_turning_red = currently_green - new_green
        if roads_turning_red:
            for road in roads_turning_red:
                self._set_light(road, LightState.YELLOW)
            logger.info("YELLOW phase: %s (%.1fs)", roads_turning_red, self._yellow_seconds)
            time.sleep(self._yellow_seconds)

        self._all_red()
        logger.debug("ALL RED safety gap (%.1fs)", self._safety_delay)
        time.sleep(self._safety_delay)

        for road in new_green:
            self._set_light(road, LightState.GREEN)

        logger.info("Traffic lights: GREEN=%s", new_green)

    def _set_light(self, road: str, state: LightState) -> None:
        if road not in self._leds:
            return

        leds = self._leds[road]
        for led in leds.values():
            led.off()

        if state == LightState.RED:
            leds["red"].on()
        elif state == LightState.YELLOW:
            leds["yellow"].on()
        elif state == LightState.GREEN:
            leds["green"].on()

        self._current_states[road] = state

    def _all_red(self) -> None:
        for road in self._leds:
            self._set_light(road, LightState.RED)

    def get_states(self) -> dict[str, str]:
        return {road: state.value for road, state in self._current_states.items()}

    def shutdown(self) -> None:
        self._all_red()
        self._initialized = False
        logger.info("Traffic light controller shut down (all RED)")


class _MockLED:
    def __init__(self, name: str) -> None:
        self._name = name
        self._on = False

    def on(self) -> None:
        self._on = True

    def off(self) -> None:
        self._on = False

    @property
    def is_lit(self) -> bool:
        return self._on
