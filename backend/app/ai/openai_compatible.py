"""Generic OpenAI-compatible LLM and Embedding provider."""
from __future__ import annotations

import json
import time
from typing import Any, TypeVar

from openai import OpenAI
from pydantic import BaseModel

from app.ai.provider import ChatModel, EmbeddingModel, ProviderMetadata
from app.core.config import settings

T = TypeVar("T", bound=BaseModel)


def _build_client() -> OpenAI:
    return OpenAI(
        base_url=settings.OPENAI_COMPATIBLE_BASE_URL,
        api_key=settings.OPENAI_COMPATIBLE_API_KEY,
        timeout=float(settings.LLM_TIMEOUT_SECONDS),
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


class OpenAICompatibleChatModel(ChatModel):
    def __init__(self, client: Any | None = None) -> None:
        self._client = client or _build_client()
        self.model = settings.OPENAI_COMPATIBLE_MODEL
        self.metadata = ProviderMetadata(
            mode=f"llm:openai_compatible/{self.model}",
            provider_name="openai_compatible",
            model_name=self.model,
            embedding_model=settings.OPENAI_COMPATIBLE_EMBEDDING_MODEL or "local-lexical-hashing",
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
                model=self.model,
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
                model=self.model,
                messages=messages,
                temperature=0.1,
            )
            return resp.choices[0].message.content or ""

        return _with_backoff(_call, settings.LLM_MAX_RETRIES)

    def health_check(self) -> tuple[bool, str]:
        try:
            text = self.generate_text("Reply with OK.", "Respond concisely with OK.")
            return True, f"OpenAI-compatible endpoint reachable ({self.model}): {text[:40]}"
        except Exception as exc:
            return False, f"OpenAI-compatible check failed: {type(exc).__name__}"


class OpenAICompatibleEmbeddingModel(EmbeddingModel):
    def __init__(self, client: Any | None = None) -> None:
        self._client = client or _build_client()
        self.model_name = settings.OPENAI_COMPATIBLE_EMBEDDING_MODEL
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
