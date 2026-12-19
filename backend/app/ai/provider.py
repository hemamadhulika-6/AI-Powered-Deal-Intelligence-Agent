"""AI Provider interfaces, metadata, retry/fallback wrapper, and factory."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TypeVar

from pydantic import BaseModel

from app.core.config import settings
from app.core.logging import logger

T = TypeVar("T", bound=BaseModel)


@dataclass
class ProviderMetadata:
    mode: str
    provider_name: str
    model_name: str
    embedding_model: str
    is_fallback: bool = False
    fallback_reason: str | None = None


class ChatModel(ABC):
    metadata: ProviderMetadata

    @abstractmethod
    def generate_structured(
        self,
        prompt: str,
        schema_cls: type[T],
        system_prompt: str = "",
    ) -> T:
        raise NotImplementedError

    @abstractmethod
    def generate_text(self, prompt: str, system_prompt: str = "") -> str:
        raise NotImplementedError

    def health_check(self) -> tuple[bool, str]:
        return True, "Local deterministic rules active"


class EmbeddingModel(ABC):
    model_name: str
    is_lexical: bool

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError

    @abstractmethod
    def embed_query(self, text: str) -> list[float]:
        raise NotImplementedError


class FallbackChatModel(ChatModel):
    """Wraps an external ChatModel and falls back gracefully to LocalChatModel on failure."""

    def __init__(self, primary: ChatModel, fallback: ChatModel) -> None:
        self.primary = primary
        self.fallback = fallback
        self.metadata = primary.metadata

    def generate_structured(
        self,
        prompt: str,
        schema_cls: type[T],
        system_prompt: str = "",
    ) -> T:
        try:
            self.metadata = self.primary.metadata
            return self.primary.generate_structured(prompt, schema_cls, system_prompt)
        except Exception as exc:
            logger.warning(f"Primary LLM structured call failed ({type(exc).__name__}); falling back to local mode.")
            self.metadata = ProviderMetadata(
                mode="local-deterministic",
                provider_name=self.primary.metadata.provider_name,
                model_name=self.fallback.metadata.model_name,
                embedding_model=self.fallback.metadata.embedding_model,
                is_fallback=True,
                fallback_reason="External model unavailable, local deterministic mode used",
            )
            return self.fallback.generate_structured(prompt, schema_cls, system_prompt)

    def generate_text(self, prompt: str, system_prompt: str = "") -> str:
        try:
            self.metadata = self.primary.metadata
            return self.primary.generate_text(prompt, system_prompt)
        except Exception as exc:
            logger.warning(f"Primary LLM text call failed ({type(exc).__name__}); falling back to local mode.")
            self.metadata = ProviderMetadata(
                mode="local-deterministic",
                provider_name=self.primary.metadata.provider_name,
                model_name=self.fallback.metadata.model_name,
                embedding_model=self.fallback.metadata.embedding_model,
                is_fallback=True,
                fallback_reason="External model unavailable, local deterministic mode used",
            )
            return self.fallback.generate_text(prompt, system_prompt)

    def health_check(self) -> tuple[bool, str]:
        return self.primary.health_check()


class FallbackEmbeddingModel(EmbeddingModel):
    """Wraps an external EmbeddingModel and falls back to LocalEmbeddingModel on error."""

    def __init__(self, primary: EmbeddingModel, fallback: EmbeddingModel) -> None:
        self.primary = primary
        self.fallback = fallback
        self.model_name = primary.model_name
        self.is_lexical = primary.is_lexical

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        try:
            self.model_name = self.primary.model_name
            self.is_lexical = self.primary.is_lexical
            return self.primary.embed_texts(texts)
        except Exception as exc:
            logger.warning(f"Primary embedding call failed ({type(exc).__name__}); falling back to local lexical vectors.")
            self.model_name = self.fallback.model_name
            self.is_lexical = True
            return self.fallback.embed_texts(texts)

    def embed_query(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]


def get_ai_providers() -> tuple[ChatModel, EmbeddingModel]:
    """Build configured ChatModel and EmbeddingModel based on runtime settings."""
    from app.ai.local_provider import LocalChatModel, LocalEmbeddingModel

    local_chat = LocalChatModel()
    local_embed = LocalEmbeddingModel(dim=settings.EMBEDDING_DIM)

    provider = settings.AI_PROVIDER
    if provider == "azure_foundry":
        has_auth = bool(settings.AZURE_AI_FOUNDRY_API_KEY or settings.AZURE_USE_ENTRA_AUTH)
        if settings.AZURE_AI_FOUNDRY_ENDPOINT and has_auth and settings.AZURE_CHAT_DEPLOYMENT:
            from app.ai.azure_foundry import AzureFoundryChatModel, AzureFoundryEmbeddingModel

            primary_chat = AzureFoundryChatModel()
            if settings.AZURE_EMBEDDING_DEPLOYMENT:
                primary_embed: EmbeddingModel = AzureFoundryEmbeddingModel()
            else:
                primary_embed = local_embed
            return (
                FallbackChatModel(primary_chat, local_chat),
                FallbackEmbeddingModel(primary_embed, local_embed),
            )
    elif provider == "openai_compatible":
        if (
            settings.OPENAI_COMPATIBLE_BASE_URL
            and settings.OPENAI_COMPATIBLE_API_KEY
            and settings.OPENAI_COMPATIBLE_MODEL
        ):
            from app.ai.openai_compatible import (
                OpenAICompatibleChatModel,
                OpenAICompatibleEmbeddingModel,
            )

            primary_chat = OpenAICompatibleChatModel()
            if settings.OPENAI_COMPATIBLE_EMBEDDING_MODEL:
                primary_embed = OpenAICompatibleEmbeddingModel()
            else:
                primary_embed = local_embed
            return (
                FallbackChatModel(primary_chat, local_chat),
                FallbackEmbeddingModel(primary_embed, local_embed),
            )

    return local_chat, local_embed
