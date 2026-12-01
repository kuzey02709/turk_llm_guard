from abc import ABC, abstractmethod

from core.models import MetricsData


class MetricsInterface(ABC):
    @abstractmethod
    async def record(self, data: MetricsData) -> None:
        raise NotImplementedError

    @abstractmethod
    async def summary(self) -> dict[str, float | int]:
        raise NotImplementedError