"""
LLM Factory (Creational Pattern)

Factory para criar instâncias de LLM providers.
Design Pattern: Factory Method
"""
import os
import logging
from typing import Optional

from app.interfaces.llm_provider import ILLMProvider
from app.configs.settings import llm_settings

logger = logging.getLogger(__name__)


class LLMFactory:
    """
    Factory para criar LLM providers.
    
    Design Pattern: Factory Method
    Responsabilidade: Centralizar criação de LLM providers
    """
    
    @staticmethod
    def create(provider_name: Optional[str] = None) -> ILLMProvider:
        """
        Cria instância de LLM provider.
        
        Args:
            provider_name: Nome do provider ('anthropic', 'openai', ou 'litellm')
                          Se None, usa configuração ou auto-detecção
        
        Returns:
            ILLMProvider: Instância do provider
            
        Raises:
            ValueError: Se provider inválido ou sem API keys
        """
        # Determina qual provider usar
        provider = provider_name or llm_settings.llm_provider.lower()
        
        # Lazy import para evitar dependências desnecessárias
        if provider == "anthropic":
            return LLMFactory._create_anthropic()
        elif provider == "openai":
            return LLMFactory._create_openai()
        elif provider == "litellm":
            return LLMFactory._create_litellm()
        else:
            # Auto-detecção baseada em API keys disponíveis
            return LLMFactory._auto_detect()
    
    @staticmethod
    def _create_anthropic() -> ILLMProvider:
        """Cria Anthropic provider."""
        from app.implementations.llm_providers.anthropic_provider import AnthropicProvider
        
        if not llm_settings.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY not configured")
        
        provider = AnthropicProvider(
            api_key=llm_settings.anthropic_api_key,
            default_model=llm_settings.anthropic_model
        )
        logger.info(f"✅ Created Anthropic provider with model: {provider.get_default_model()}")
        return provider
    
    @staticmethod
    def _create_openai() -> ILLMProvider:
        """Cria OpenAI provider."""
        from app.implementations.llm_providers.openai_provider import OpenAIProvider
        
        if not llm_settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY not configured")
        
        provider = OpenAIProvider(
            api_key=llm_settings.openai_api_key,
            default_model=llm_settings.openai_model
        )
        logger.info(f"✅ Created OpenAI provider with model: {provider.get_default_model()}")
        return provider
    
    @staticmethod
    def _create_litellm() -> ILLMProvider:
        """
        Cria LiteLLM provider com fallbacks automáticos.
        
        Configura múltiplos modelos (Gemini, OpenAI, GeminiPro) com fallbacks.
        """
        from app.implementations.llm_providers.litellm_provider import LiteLLMProvider
        
        # Determinar modelo primário baseado na configuração
        primary_model = llm_settings.litellm_primary_model
        
        # Construir lista de fallbacks baseado nos modelos configurados
        fallback_models = []
        
        # Adicionar modelos configurados como fallbacks (exceto o primário)
        available_models = []
        
        if llm_settings.gemini_model and llm_settings.gemini_api_key:
            model_name = f"gemini/{llm_settings.gemini_model.replace('gemini/', '')}"
            available_models.append(model_name)
            
        if llm_settings.openai_model and llm_settings.openai_api_key:
            model_name = f"openai/{llm_settings.openai_model.replace('openai/', '')}"
            available_models.append(model_name)
            
        if llm_settings.geminipro_model and llm_settings.geminipro_api_key:
            model_name = f"gemini/{llm_settings.geminipro_model.replace('gemini/', '')}"
            available_models.append(model_name)
        
        # Remover modelo primário da lista de fallbacks
        fallback_models = [m for m in available_models if m != primary_model]
        
        # Validar que temos pelo menos um modelo configurado
        if not primary_model:
            raise ValueError(
                "LiteLLM requer ao menos um modelo configurado. "
                "Configure LITELLM_PRIMARY_MODEL, GEMINI_MODEL, OPENAI_MODEL ou GEMINIPRO_MODEL"
            )
        
        provider = LiteLLMProvider(
            default_model=primary_model,
            api_base=llm_settings.litellm_api_base,
            fallback_models=fallback_models if fallback_models else None
        )
        
        logger.info(f"✅ Created LiteLLM provider")
        logger.info(f"   Primary model: {primary_model}")
        if fallback_models:
            logger.info(f"   Fallback models: {', '.join(fallback_models)}")
        
        return provider
    
    @staticmethod
    def _auto_detect() -> ILLMProvider:
        """Auto-detecta provider baseado em API keys."""
        # Preferir LiteLLM se múltiplas keys disponíveis
        available_keys = []
        if llm_settings.anthropic_api_key:
            available_keys.append("anthropic")
        if llm_settings.openai_api_key:
            available_keys.append("openai")
        if llm_settings.gemini_api_key:
            available_keys.append("gemini")
        if llm_settings.geminipro_api_key:
            available_keys.append("geminipro")
        
        # Se tem múltiplas keys, usar LiteLLM com fallbacks
        if len(available_keys) >= 2:
            logger.info(f"Multiple API keys found: {', '.join(available_keys)}, using LiteLLM with fallbacks")
            return LLMFactory._create_litellm()
        
        # Caso contrário, usar provider específico
        if llm_settings.anthropic_api_key:
            logger.info("Using Anthropic (API key found)")
            return LLMFactory._create_anthropic()
        
        if llm_settings.openai_api_key:
            logger.info("Using OpenAI (API key found)")
            return LLMFactory._create_openai()
        
        if llm_settings.gemini_api_key or llm_settings.geminipro_api_key:
            logger.info("Using LiteLLM with Gemini (API key found)")
            return LLMFactory._create_litellm()
        
        raise ValueError(
            "No LLM API keys configured. "
            "Set ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY, or GEMINIPRO_API_KEY"
        )

