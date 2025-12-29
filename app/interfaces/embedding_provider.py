"""
Interface: Embedding Provider (Abstração)

Define o contrato para provedores de embeddings.
"""
from abc import ABC, abstractmethod
from typing import List


class IEmbeddingProvider(ABC):
    """
    Interface abstrata para provedores de embeddings.

    Implementações: OpenAIEmbeddingProvider, AnthropicEmbeddingProvider
    Design Pattern: Strategy
    """

    @abstractmethod
    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Gera embeddings para uma lista de textos.

        Args:
            texts: Lista de textos para embeddar

        Returns:
            Lista de embeddings (vetores)
        """
        pass

    @abstractmethod
    def get_dimensions(self) -> int:
        """Retorna as dimensões do embedding."""
        pass
