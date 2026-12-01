from abc import ABC, abstractmethod

from core.models import LLMRequest
from interfaces.provider import ProviderInterface


class RouterInterface(ABC):
    @abstractmethod
    async def select_providers(self, request: LLMRequest) -> list[ProviderInterface]:
        raise NotImplementedError