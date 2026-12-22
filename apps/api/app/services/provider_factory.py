from app.core.config import Settings
from app.services.contracts import LLMProvider
from app.services.mock_provider import MockLLMProvider
from app.services.openai_provider import OpenAIProvider
from app.services.openrouter_provider import OpenRouterProvider
from app.services.perplexity_provider import PerplexityProvider


def create_llm_provider(settings: Settings) -> LLMProvider:
    """Create server-side providers only; routes must never expose these instances to clients."""
    if settings.llm_provider == "mock":
        return MockLLMProvider()
    if settings.llm_provider == "perplexity":
        return PerplexityProvider(
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            timeout_seconds=settings.llm_timeout_seconds,
            max_output_tokens=settings.llm_max_output_tokens,
            base_url=settings.llm_base_url or "https://api.perplexity.ai/orchestrator/v1",
        )
    if settings.llm_provider == "openrouter":
        return OpenRouterProvider(
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            timeout_seconds=settings.llm_timeout_seconds,
            max_output_tokens=settings.llm_max_output_tokens,
            base_url=settings.llm_base_url or "https://openrouter.ai/api/v1",
        )
    if settings.llm_provider == "openai":
        return OpenAIProvider(
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            timeout_seconds=settings.llm_timeout_seconds,
            max_output_tokens=settings.llm_max_output_tokens,
            base_url=settings.llm_base_url or "https://api.openai.com/v1",
        )
    raise ValueError(f"LLM provider '{settings.llm_provider}' is not implemented yet")
