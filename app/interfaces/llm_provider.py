"""
Interface: LLM Provider (Abstração)

Define o contrato para provedores de LLM.
Strategy Pattern: permite trocar providers facilmente.
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any
from dataclasses import dataclass


@dataclass
class LLMMessage:
    """Mensagem para o LLM."""
    role: str  # 'system', 'user', 'assistant'
    content: str


@dataclass
class LLMResponse:
    """Resposta do LLM."""
    content: str
    model: str
    usage: Dict[str, int]


class ILLMProvider(ABC):
    """
    Interface abstrata para provedores de LLM.
    
    Implementações: AnthropicProvider, OpenAIProvider
    Design Pattern: Strategy
    """
    
    @abstractmethod
    async def generate(
        self,
        messages: List[LLMMessage],
        model: str = None,
        temperature: float = 0.7,
        max_tokens: int = 4000
    ) -> LLMResponse:
        """
        Gera resposta do LLM.
        
        Args:
            messages: Lista de mensagens
            model: Modelo a usar (None = default)
            temperature: Temperatura (0-1)
            max_tokens: Máximo de tokens
            
        Returns:
            LLMResponse com a resposta gerada
        """
        pass
    
    @abstractmethod
    def get_default_model(self) -> str:
        """Retorna o modelo padrão do provider."""
        pass

