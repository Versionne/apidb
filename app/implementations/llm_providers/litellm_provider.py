"""
Implementação: Provedor LiteLLM (Multi-LLM com fallbacks)

Provider que suporta 100+ LLMs através do LiteLLM.
Suporta OpenAI, Anthropic, Gemini, Groq, Azure, Ollama, etc.
"""
import json
import os
import logging
from typing import Dict, Any, List, Optional
from app.interfaces.llm_provider import ILLMProvider, LLMMessage, LLMResponse

logger = logging.getLogger(__name__)


class LiteLLMProvider(ILLMProvider):
    """
    Provedor universal usando LiteLLM.
    
    Suporta: OpenAI, Anthropic, Gemini, Groq, Ollama, Azure, etc.
    Com fallbacks automáticos e cost tracking.
    
    Requer: pip install litellm
    """
    
    def __init__(
        self, 
        default_model: str = "gpt-4o-mini",
        api_base: Optional[str] = None,
        fallback_models: Optional[List[str]] = None,
        **kwargs
    ):
        """
        Inicializa o provider LiteLLM.
        
        Args:
            default_model: Modelo padrão (ex: "gpt-4o-mini", "gemini/gemini-2.0-flash")
            api_base: URL do LiteLLM proxy (se usar)
            fallback_models: Lista de modelos para fallback automático
            **kwargs: Configurações adicionais do LiteLLM
        """
        self.default_model = default_model
        self.api_base = api_base
        self.fallback_models = fallback_models or []
        self.extra_config = kwargs
        self._litellm = None
        
        logger.info(f"🚀 Inicializando LiteLLMProvider")
        logger.info(f"   Modelo primário: {default_model}")
        if fallback_models:
            logger.info(f"   Fallbacks: {', '.join(fallback_models)}")
        
    def _get_litellm(self):
        """Lazy loading do módulo litellm."""
        if self._litellm is None:
            try:
                import litellm
                
                # Configurar proxy se fornecido
                if self.api_base:
                    litellm.api_base = self.api_base
                    logger.info(f"   API Base: {self.api_base}")
                
                # Ativar logs detalhados em desenvolvimento
                if os.getenv("DEBUG", "").lower() == "true":
                    litellm.set_verbose = True
                    
                self._litellm = litellm
                
            except ImportError as e:
                logger.error("❌ LiteLLM SDK não instalado!")
                raise ImportError(
                    "LiteLLM SDK não instalado. "
                    "Instale com: pip install litellm"
                ) from e
        return self._litellm
    
    async def generate(
        self,
        messages: List[LLMMessage],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        model: Optional[str] = None
    ) -> LLMResponse:
        """
        Gera resposta usando LiteLLM (com fallbacks automáticos).
        
        Se o modelo primário falhar, tenta automaticamente os fallbacks.
        """
        litellm = self._get_litellm()
        model_to_use = model or self.default_model
        
        # Converte mensagens para formato OpenAI
        formatted_messages = [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]
        
        # Kwargs para LiteLLM
        kwargs = {
            "model": model_to_use,
            "messages": formatted_messages,
            "temperature": temperature,
        }
        
        # Adicionar fallbacks se configurados
        if self.fallback_models:
            kwargs["fallbacks"] = self.fallback_models
        
        if max_tokens:
            kwargs["max_tokens"] = max_tokens
        
        # Adicionar configurações extras
        kwargs.update(self.extra_config)
        
        try:
            # Usar completion assíncrono com fallbacks
            logger.debug(f"🔄 Chamando LiteLLM com modelo: {model_to_use}")
            response = await litellm.acompletion(**kwargs)
            
            # Log de sucesso
            actual_model = response.model if hasattr(response, 'model') else model_to_use
            logger.info(f"✅ Resposta recebida do modelo: {actual_model}")
            
            # Calcular custo se disponível
            cost = None
            if hasattr(response, '_hidden_params') and 'response_cost' in response._hidden_params:
                cost = response._hidden_params['response_cost']
                logger.info(f"💰 Custo da chamada: ${cost:.6f}")
            
            return LLMResponse(
                content=response.choices[0].message.content,
                raw_response=dict(response) if hasattr(response, '__dict__') else {},
                model=actual_model,
                tokens_used=response.usage.total_tokens if response.usage else None
            )
            
        except Exception as e:
            logger.error(f"❌ Erro ao chamar LiteLLM: {str(e)}")
            raise
    
    async def generate_json(
        self,
        messages: List[LLMMessage],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        model: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Gera resposta estruturada em JSON usando response_format.
        
        Usa o recurso de JSON mode dos LLMs para garantir saída estruturada.
        """
        litellm = self._get_litellm()
        model_to_use = model or self.default_model
        
        # Converte mensagens
        formatted_messages = [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]
        
        # Adiciona instrução JSON no system message
        formatted_messages.insert(0, {
            "role": "system",
            "content": "Você deve responder APENAS com JSON válido, sem texto adicional."
        })
        
        kwargs = {
            "model": model_to_use,
            "messages": formatted_messages,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }
        
        # Adicionar fallbacks
        if self.fallback_models:
            kwargs["fallbacks"] = self.fallback_models
        
        if max_tokens:
            kwargs["max_tokens"] = max_tokens
        
        kwargs.update(self.extra_config)
        
        try:
            logger.debug(f"🔄 Gerando JSON com modelo: {model_to_use}")
            response = await litellm.acompletion(**kwargs)
            content = response.choices[0].message.content
            
            # Parse JSON
            try:
                json_response = json.loads(content)
                logger.info(f"✅ JSON gerado com sucesso")
                return json_response
            except json.JSONDecodeError as e:
                logger.error(f"❌ LLM não retornou JSON válido: {e}")
                logger.error(f"   Resposta: {content[:200]}...")
                raise ValueError(f"LLM não retornou JSON válido: {e}\nResposta: {content}")
                
        except Exception as e:
            logger.error(f"❌ Erro ao gerar JSON: {str(e)}")
            raise
    
    def get_default_model(self) -> str:
        """Retorna o modelo padrão do provider."""
        return self.default_model
    
    def estimate_tokens(self, text: str) -> int:
        """
        Estima tokens usando litellm.token_counter.
        
        LiteLLM tem contadores específicos para cada modelo.
        """
        try:
            litellm = self._get_litellm()
            return litellm.token_counter(model=self.default_model, text=text)
        except Exception as e:
            logger.warning(f"⚠️ Erro ao contar tokens com LiteLLM: {e}")
            # Aproximação: ~4 caracteres por token
            return len(text) // 4
    
    def get_supported_models(self) -> List[str]:
        """
        Retorna lista de modelos suportados (primário + fallbacks).
        """
        models = [self.default_model]
        if self.fallback_models:
            models.extend(self.fallback_models)
        return models

