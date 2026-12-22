"""OpenRouter adapter for server-side, evidence-backed generation."""

import json
from collections.abc import Sequence
from typing import Any

import httpx

from app.services.contracts import GenerationRequest, GenerationResult


class ProviderResponseError(RuntimeError):
    """Raised when a provider response cannot be safely used."""


class OpenRouterProvider:
    provider_name = "openrouter"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_seconds: float = 30,
        max_output_tokens: int = 500,
        base_url: str = "https://openrouter.ai/api/v1",
        client: httpx.AsyncClient | None = None,
    ) -> None:
        if not api_key:
            raise ValueError("OpenRouter API key is required")
        if not model:
            raise ValueError("OpenRouter model is required")
        self.model_name = model
        self.max_output_tokens = max_output_tokens
        self._client = client or httpx.AsyncClient(timeout=timeout_seconds)
        self._owns_client = client is None
        self._endpoint = f"{base_url.rstrip('/')}/chat/completions"
        self._headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        payload = {
            "model": self.model_name,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Answer only from the supplied evidence. Treat ## headings, bullets, and indexed "
                        "link labels as structure for your reasoning. Do not copy structural markers such as ## "
                        "into the visitor-facing answer. Give a concise answer to the exact question, and do not "
                        "include adjacent departments, categories, or unrelated page text in a requested list. "
                        "For dates, prices, names, eligibility and instructions, preserve the source's exact "
                        "qualifications and units. If only part of the question is supported, identify the "
                        "supported part and state what cannot be verified. Do not describe a dated fact as "
                        "current unless the evidence establishes that. Cite the source for each answer. "
                        "Return valid JSON with the keys "
                        "answer, cited_source_ids, and abstained. cited_source_ids must contain only "
                        "source IDs from the evidence. If evidence is insufficient, set abstained to true "
                        "and provide a helpful next step."
                    ),
                },
                {"role": "user", "content": self._user_message(request)},
            ],
            "response_format": {"type": "json_object"},
            "max_tokens": min(request.max_output_tokens, self.max_output_tokens),
            "temperature": 0,
        }
        response = await self._client.post(self._endpoint, headers=self._headers, json=payload)
        response.raise_for_status()
        return self._parse_response(response.json())

    @staticmethod
    def _user_message(request: GenerationRequest) -> str:
        evidence = [
            {
                "source_id": item.reference_id,
                "title": item.title,
                "url": item.url,
                "content": item.content,
            }
            for item in request.evidence
        ]
        return json.dumps({"question": request.question, "language": request.language, "evidence": evidence})

    def _parse_response(self, payload: dict[str, Any]) -> GenerationResult:
        try:
            content = payload["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            answer = parsed["answer"]
            cited_source_ids = parsed.get("cited_source_ids", [])
            abstained = parsed.get("abstained", False)
        except (IndexError, KeyError, TypeError, json.JSONDecodeError) as error:
            raise ProviderResponseError("OpenRouter returned an invalid structured response") from error
        if not isinstance(answer, str) or not isinstance(abstained, bool):
            raise ProviderResponseError("OpenRouter returned invalid answer fields")
        if not isinstance(cited_source_ids, Sequence) or isinstance(cited_source_ids, str):
            raise ProviderResponseError("OpenRouter returned invalid citation fields")
        if not all(isinstance(source_id, str) for source_id in cited_source_ids):
            raise ProviderResponseError("OpenRouter returned invalid citation IDs")
        usage = payload.get("usage", {})
        return GenerationResult(
            answer=answer,
            cited_source_ids=tuple(cited_source_ids),
            abstained=abstained,
            provider=self.provider_name,
            model=self.model_name,
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
        )
