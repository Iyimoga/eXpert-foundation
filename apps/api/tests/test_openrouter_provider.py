import json

import httpx
import pytest
from app.services.contracts import Evidence, GenerationRequest
from app.services.openrouter_provider import OpenRouterProvider, ProviderResponseError


@pytest.mark.asyncio
async def test_openrouter_request_keeps_key_in_authorization_header_only() -> None:
    observed: dict[str, object] = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        observed["authorization"] = request.headers["Authorization"]
        observed["payload"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "answer": "Bring the completed form.",
                                    "cited_source_ids": ["source-1"],
                                    "abstained": False,
                                }
                            )
                        }
                    }
                ],
                "usage": {"prompt_tokens": 11, "completion_tokens": 8},
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = OpenRouterProvider(api_key="test-secret", model="test-model", client=client)
    result = await provider.generate(
        GenerationRequest(
            question="What should I bring?",
            evidence=[Evidence("source-1", "chunk-1", "Admissions guide", "Bring the form.")],
            max_output_tokens=900,
        )
    )

    assert observed["authorization"] == "Bearer test-secret"
    assert "test-secret" not in json.dumps(observed["payload"])
    assert observed["payload"]["max_tokens"] == 500
    assert result.cited_source_ids == ("source-1",)
    assert result.input_tokens == 11
    await client.aclose()


@pytest.mark.asyncio
async def test_openrouter_rejects_invalid_structured_response() -> None:
    async def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": "not-json"}}]})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = OpenRouterProvider(api_key="test-secret", model="test-model", client=client)

    with pytest.raises(ProviderResponseError):
        await provider.generate(GenerationRequest(question="Question", evidence=[]))
    await client.aclose()
