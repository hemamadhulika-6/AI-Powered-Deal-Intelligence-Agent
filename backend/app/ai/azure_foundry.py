"""Azure AI Foundry provider using the official openai SDK (and optional azure-identity Entra ID)."""
from __future__ import annotations

import json
import time
from typing import Any, TypeVar

from openai import AzureOpenAI, OpenAI
from pydantic import BaseModel

from app.ai.provider import ChatModel, EmbeddingModel, ProviderMetadata
from app.core.config import settings

T = TypeVar("T", bound=BaseModel)


def _build_azure_client() -> OpenAI | AzureOpenAI:
    endpoint = settings.AZURE_AI_FOUNDRY_ENDPOINT.strip().rstrip("/")
    timeout = float(settings.LLM_TIMEOUT_SECONDS)

    if settings.AZURE_USE_ENTRA_AUTH:
        from azure.identity import DefaultAzureCredential, get_bearer_token_provider

        token_provider = get_bearer_token_provider(
            DefaultAzureCredential(),
            "https://ai.azure.com/.default",
        )
        if endpoint.endswith("/openai/v1"):
            return OpenAI(base_url=f"{endpoint}/", api_key=token_provider, timeout=timeout, max_retries=0)
        return AzureOpenAI(
            azure_endpoint=endpoint,
            azure_ad_token_provider=token_provider,
            api_version=settings.AZURE_AI_FOUNDRY_API_VERSION,
            timeout=timeout,
            max_retries=0,
        )

    api_key = settings.AZURE_AI_FOUNDRY_API_KEY
    if "/openai/v1" in endpoint or "/models" in endpoint:
        base_url = endpoint if endpoint.endswith("/") else f"{endpoint}/"
        return OpenAI(base_url=base_url, api_key=api_key, timeout=timeout, max_retries=0)

    return AzureOpenAI(
        azure_endpoint=endpoint,
        api_key=api_key,
        api_version=settings.AZURE_AI_FOUNDRY_API_VERSION,
        timeout=timeout,
        max_retries=0,
    )


def _with_backoff(fn, max_retries: int):
    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            return fn()
        except Exception as exc:
            last_exc = exc
            if attempt < max_retries:
                time.sleep(min(2.0 ** attempt * 0.5, 4.0))
    assert last_exc is not None
    raise last_exc


class AzureFoundryChatModel(ChatModel):
    def __init__(self, client: Any | None = None) -> None:
        self._client = client or _build_azure_client()
        self.deployment = settings.AZURE_CHAT_DEPLOYMENT
        self.metadata = ProviderMetadata(
            mode=f"llm:azure_foundry/{self.deployment}",
            provider_name="azure_foundry",
            model_name=self.deployment,
            embedding_model=settings.AZURE_EMBEDDING_DEPLOYMENT or "local-lexical-hashing",
            is_fallback=False,
        )

    def generate_structured(
        self,
        prompt: str,
        schema_cls: type[T],
        system_prompt: str = "",
    ) -> T:
        schema_json = json.dumps(schema_cls.model_json_schema(), indent=2)
        messages = [
            {
                "role": "system",
                "content": f"{system_prompt}\nRespond ONLY with valid JSON matching this schema:\n{schema_json}",
            },
            {"role": "user", "content": prompt},
        ]

        def _call():
            resp = self._client.chat.completions.create(
                model=self.deployment,
                messages=messages,
                temperature=0,
                response_format={"type": "json_object"},
            )
            raw = resp.choices[0].message.content or "{}"
            return schema_cls.model_validate_json(raw)

        return _with_backoff(_call, settings.LLM_MAX_RETRIES)

    def generate_text(self, prompt: str, system_prompt: str = "") -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        def _call():
            resp = self._client.chat.completions.create(
                model=self.deployment,
                messages=messages,
                temperature=0.1,
            )
            return resp.choices[0].message.content or ""

        return _with_backoff(_call, settings.LLM_MAX_RETRIES)

    def health_check(self) -> tuple[bool, str]:
        try:
            text = self.generate_text("Reply with OK.", "Respond concisely with OK.")
            return True, f"Azure AI Foundry reachable ({self.deployment}): {text[:40]}"
        except Exception as exc:
            return False, f"Azure AI Foundry check failed: {type(exc).__name__}"


class AzureFoundryEmbeddingModel(EmbeddingModel):
    def __init__(self, client: Any | None = None) -> None:
        self._client = client or _build_azure_client()
        self.model_name = settings.AZURE_EMBEDDING_DEPLOYMENT
        self.is_lexical = False

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        def _call():
            resp = self._client.embeddings.create(model=self.model_name, input=texts)
            return [list(item.embedding) for item in resp.data]

        return _with_backoff(_call, settings.LLM_MAX_RETRIES)

    def embed_query(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]
