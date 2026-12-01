from abc import ABC, abstractmethod

from core.models import LLMRequest, LLMResponse


class ProviderInterface(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    async def generate(self, request: LLMRequest) -> LLMResponse:
        raise NotImplementedError