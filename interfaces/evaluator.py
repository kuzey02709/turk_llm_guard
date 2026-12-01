from abc import ABC, abstractmethod

from core.models import EvalCase, EvalResult, GuardrailResult, LLMResponse


class EvaluatorInterface(ABC):
    @abstractmethod
    async def evaluate(
        self,
        case: EvalCase,
        response: LLMResponse | None,
        guardrail_result: GuardrailResult,
    ) -> EvalResult:
        raise NotImplementedError