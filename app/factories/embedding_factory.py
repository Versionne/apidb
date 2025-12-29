"""
Embedding Factory (Creational Pattern)

Factory para criar instâncias de embedding providers.
"""
import logging
from typing import Optional

from app.interfaces.embedding_provider import IEmbeddingProvider
from app.configs.settings import llm_settings, qdrant_settings

logger = logging.getLogger(__name__)


class EmbeddingFactory:
    """Factory para criar embedding providers."""

    @staticmethod
    def create(provider_name: Optional[str] = None) -> IEmbeddingProvider:
        """Cria instância de embedding provider."""
        provider = provider_name or "openai"  # Default para OpenAI

        if provider == "openai":
            return EmbeddingFactory._create_openai()
        else:
            raise ValueError(f"Unsupported embedding provider: {provider}")

    @staticmethod
    def _create_openai() -> IEmbeddingProvider:
        """Cria OpenAI embedding provider."""
        from app.implementations.embedding_providers.openai_provider import OpenAIEmbeddingProvider

        if not llm_settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY not configured")

        provider = OpenAIEmbeddingProvider(
            api_key=llm_settings.openai_api_key,
            model=qdrant_settings.qdrant_vector_size == 1536 and "text-embedding-ada-002" or "text-embedding-3-small"
        )

        logger.info("✅ Created OpenAI embedding provider")
        return provider
