"""Direct OpenAI API adapter using the existing provider-neutral contract."""

from app.services.openrouter_provider import OpenRouterProvider


class OpenAIProvider(OpenRouterProvider):
    """OpenAI Chat Completions adapter; API usage is billed separately from Azure."""

    provider_name = "openai"

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("base_url", "https://api.openai.com/v1")
        super().__init__(**kwargs)
