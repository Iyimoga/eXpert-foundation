"""Perplexity Orchestrator adapter for answers from supplied evidence."""

from app.services.openrouter_provider import OpenRouterProvider


class PerplexityProvider(OpenRouterProvider):
    provider_name = "perplexity"

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("base_url", "https://api.perplexity.ai/orchestrator/v1")
        super().__init__(**kwargs)
