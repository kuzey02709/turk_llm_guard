from abc import ABC, abstractmethod

from core.models import LLMRequest, LLMResponse


class CacheInterface(ABC):
    @abstractmethod
    def build_key(self, request: LLMRequest) -> str:
        raise NotImplementedError

    @abstractmethod
    async def get(self, key: str) -> LLMResponse | None:
        raise NotImplementedError

    @abstractmethod
    async def set(self, key: str, response: LLMResponse, ttl_seconds: int = 3600) -> None:
        raise NotImplementedError