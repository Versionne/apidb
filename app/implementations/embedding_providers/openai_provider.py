"""
OpenAI Embedding Provider

Provider para gerar embeddings usando OpenAI.
"""
import logging
from typing import List
import openai

from app.interfaces.embedding_provider import IEmbeddingProvider

logger = logging.getLogger(__name__)


class OpenAIEmbeddingProvider(IEmbeddingProvider):
    """Provider de embeddings usando OpenAI."""

    def __init__(self, api_key: str, model: str = "text-embedding-ada-002"):
        self.client = openai.AsyncOpenAI(api_key=api_key)
        self.model = model
        self._dimensions = 1536  # ada-002 tem 1536 dimensões

    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Gera embeddings usando OpenAI."""
        try:
            response = await self.client.embeddings.create(
                input=texts,
                model=self.model
            )

            embeddings = [data.embedding for data in response.data]
            logger.info("✅ Generated %d embeddings", len(embeddings))
            return embeddings

        except Exception as e:
            logger.error("❌ Error generating embeddings: %s", e)
            raise

    def get_dimensions(self) -> int:
        """Retorna dimensões do modelo."""
        return self._dimensions
