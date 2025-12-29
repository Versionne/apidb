"""
Implementação: Provedor Anthropic (Claude)

Provider concreto para usar Claude da Anthropic.
"""
import json
import os
from typing import Dict, Any, List, Optional
from app.interfaces.llm_provider import ILLMProvider, LLMMessage, LLMResponse


class AnthropicProvider(ILLMProvider):
    """
    Provedor para Claude da Anthropic.
    
    Requer: pip install anthropic
    """
    
    def __init__(self, api_key: Optional[str] = None, default_model: Optional[str] = None):
        """
        Inicializa o provider Anthropic.
        
        Args:
            api_key: Chave da API (ou usa ANTHROPIC_API_KEY do ambiente)
            default_model: Modelo padrão a usar (ou usa ANTHROPIC_MODEL do ambiente)
        """
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        self.default_model = (
            default_model or 
            os.getenv("ANTHROPIC_MODEL") or 
            "claude-3-5-sonnet-20241022"
        )
        self._client = None
        
    def _get_client(self):
        """Lazy loading do client Anthropic."""
        if self._client is None:
            try:
                from anthropic import Anthropic
                self._client = Anthropic(api_key=self.api_key)
            except ImportError:
                raise ImportError(
                    "Anthropic SDK não instalado. "
                    "Instale com: pip install anthropic"
                )
        return self._client
    
    async def generate(
        self,
        messages: List[LLMMessage],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        model: Optional[str] = None
    ) -> LLMResponse:
        """Gera resposta usando Claude."""
        client = self._get_client()
        model_to_use = model or self.default_model
        max_tokens = max_tokens or 4096
        
        # Converte mensagens para formato Anthropic
        system_message = None
        formatted_messages = []
        
        for msg in messages:
            if msg.role == "system":
                system_message = msg.content
            else:
                formatted_messages.append({
                    "role": msg.role,
                    "content": msg.content
                })
        
        # Faz a chamada à API
        kwargs = {
            "model": model_to_use,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": formatted_messages
        }
        
        if system_message:
            kwargs["system"] = system_message
        
        response = client.messages.create(**kwargs)
        
        return LLMResponse(
            content=response.content[0].text,
            raw_response=response.model_dump(),
            model=model_to_use,
            tokens_used=response.usage.input_tokens + response.usage.output_tokens
        )
    
    async def generate_json(
        self,
        messages: List[LLMMessage],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        model: Optional[str] = None
    ) -> Dict[str, Any]:
        """Gera resposta estruturada em JSON."""
        # Adiciona instrução para retornar JSON
        messages_with_json = messages.copy()
        messages_with_json.append(
            LLMMessage(
                role="user",
                content="IMPORTANTE: Responda APENAS com JSON válido, sem texto adicional antes ou depois."
            )
        )
        
        response = await self.generate(
            messages=messages_with_json,
            temperature=temperature,
            max_tokens=max_tokens,
            model=model
        )
        
        # Extrai JSON da resposta
        content = response.content.strip()
        
        # Remove markdown code blocks se existirem
        if content.startswith("```json"):
            content = content[7:]
        if content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        
        content = content.strip()
        
        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            raise ValueError(f"LLM não retornou JSON válido: {e}\nResposta: {content}")
    
    def get_default_model(self) -> str:
        """Retorna o modelo padrão do provider."""
        return self.default_model
    
    def estimate_tokens(self, text: str) -> int:
        """
        Estima tokens (aproximado).
        Claude usa aproximadamente 4 caracteres por token.
        """
        return len(text) // 4

