"""
Implementação: Provedor OpenAI (GPT)

Provider concreto para usar GPT-4 e outros modelos OpenAI.
"""
import json
import os
from typing import Dict, Any, List, Optional
from app.interfaces.llm_provider import ILLMProvider, LLMMessage, LLMResponse


class OpenAIProvider(ILLMProvider):
    """
    Provedor para GPT da OpenAI.
    
    Requer: pip install openai
    """
    
    def __init__(self, api_key: Optional[str] = None, default_model: Optional[str] = None):
        """
        Inicializa o provider OpenAI.
        
        Args:
            api_key: Chave da API (ou usa OPENAI_API_KEY do ambiente)
            default_model: Modelo padrão a usar (ou usa OPENAI_MODEL do ambiente)
        """
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.default_model = (
            default_model or 
            os.getenv("OPENAI_MODEL") or 
            "gpt-4o-mini"
        )
        self._client = None
        
    def _get_client(self):
        """Lazy loading do client OpenAI."""
        if self._client is None:
            try:
                from openai import OpenAI
                self._client = OpenAI(api_key=self.api_key)
            except ImportError:
                raise ImportError(
                    "OpenAI SDK não instalado. "
                    "Instale com: pip install openai"
                )
        return self._client
    
    async def generate(
        self,
        messages: List[LLMMessage],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        model: Optional[str] = None
    ) -> LLMResponse:
        """Gera resposta usando GPT."""
        client = self._get_client()
        model_to_use = model or self.default_model
        
        # Converte mensagens para formato OpenAI
        formatted_messages = [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]
        
        # Faz a chamada à API
        kwargs = {
            "model": model_to_use,
            "messages": formatted_messages,
            "temperature": temperature
        }
        
        if max_tokens:
            kwargs["max_tokens"] = max_tokens
        
        response = client.chat.completions.create(**kwargs)
        
        return LLMResponse(
            content=response.choices[0].message.content,
            raw_response=response.model_dump(),
            model=model_to_use,
            tokens_used=response.usage.total_tokens if response.usage else None
        )
    
    async def generate_json(
        self,
        messages: List[LLMMessage],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        model: Optional[str] = None
    ) -> Dict[str, Any]:
        """Gera resposta estruturada em JSON usando response_format."""
        client = self._get_client()
        model_to_use = model or self.default_model
        
        # Converte mensagens para formato OpenAI
        formatted_messages = [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]
        
        # Adiciona instrução JSON
        formatted_messages.append({
            "role": "system",
            "content": "Responda APENAS com JSON válido."
        })
        
        # Faz a chamada à API com response_format
        kwargs = {
            "model": model_to_use,
            "messages": formatted_messages,
            "temperature": temperature,
            "response_format": {"type": "json_object"}
        }
        
        if max_tokens:
            kwargs["max_tokens"] = max_tokens
        
        response = client.chat.completions.create(**kwargs)
        content = response.choices[0].message.content
        
        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            raise ValueError(f"LLM não retornou JSON válido: {e}\nResposta: {content}")
    
    def get_default_model(self) -> str:
        """Retorna o modelo padrão do provider."""
        return self.default_model
    
    def estimate_tokens(self, text: str) -> int:
        """
        Estima tokens usando tiktoken.
        Se tiktoken não estiver disponível, usa aproximação.
        """
        try:
            import tiktoken
            encoding = tiktoken.encoding_for_model(self.default_model)
            return len(encoding.encode(text))
        except ImportError:
            # Aproximação: ~4 caracteres por token
            return len(text) // 4

