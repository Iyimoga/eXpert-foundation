import pytest
from app.core.config import Settings
from pydantic import ValidationError


def test_mock_provider_needs_no_api_key() -> None:
    settings = Settings(_env_file=None, llm_provider="mock")
    assert settings.llm_api_key == ""


def test_live_provider_requires_a_key_and_model() -> None:
    with pytest.raises(ValidationError, match="LLM_API_KEY"):
        Settings(_env_file=None, llm_provider="openrouter", llm_model="some-model")


def test_embedding_dimension_must_be_positive() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, embedding_dimensions=0)


def test_openrouter_provider_is_allowed_when_configured() -> None:
    settings = Settings(
        _env_file=None,
        llm_provider="openrouter",
        llm_api_key="test-key",
        llm_model="provider/model",
    )
    assert settings.llm_provider == "openrouter"
