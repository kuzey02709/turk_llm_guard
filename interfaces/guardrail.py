from abc import ABC, abstractmethod

from core.models import GuardrailResult


class GuardrailInterface(ABC):
    @abstractmethod
    async def check_input(self, text: str) -> GuardrailResult:
        raise NotImplementedError

    @abstractmethod
    async def check_output(self, text: str) -> GuardrailResult:
        raise NotImplementedError