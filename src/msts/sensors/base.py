from abc import ABC, abstractmethod
from typing import Any, Generic, TypeVar

from msts.models.types import SensorType

T = TypeVar("T")


class BaseSensor(ABC, Generic[T]):
    def __init__(self, sensor_type: SensorType, config: dict[str, Any]) -> None:
        self.sensor_type = sensor_type
        self.config = config
        self._enabled: bool = config.get("enabled", True)
        self._initialized = False

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def is_healthy(self) -> bool:
        return self._initialized and self._enabled

    @abstractmethod
    def initialize(self) -> None:
        ...

    @abstractmethod
    def read(self) -> T:
        ...

    @abstractmethod
    def shutdown(self) -> None:
        ...

    def check_health(self) -> dict[str, Any]:
        return {
            "sensor_type": self.sensor_type.value,
            "enabled": self._enabled,
            "initialized": self._initialized,
            "healthy": self.is_healthy,
        }
