from __future__ import annotations

from core.models import LLMRequest
from interfaces.provider import ProviderInterface
from interfaces.router import RouterInterface


class PriorityRouter(RouterInterface):
    def __init__(
        self,
        providers: list[ProviderInterface],
        model_to_provider: dict[str, str] | None = None,
    ) -> None:
        if not providers:
            raise ValueError("En az bir saglayici tanimlanmalidir.")
        self._providers = list(providers)
        self._by_name = {provider.name: provider for provider in self._providers}
        self._model_to_provider = model_to_provider or {}

    async def select_providers(self, request: LLMRequest) -> list[ProviderInterface]:
        preferred_name: str | None = None
        if request.model and request.model in self._model_to_provider:
            preferred_name = self._model_to_provider[request.model]
        elif "provider" in request.metadata:
            preferred_name = str(request.metadata["provider"])

        if preferred_name and preferred_name in self._by_name:
            primary = self._by_name[preferred_name]
            fallbacks = [p for p in self._providers if p.name != preferred_name]
            return [primary, *fallbacks]

        return list(self._providers)