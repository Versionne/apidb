"""
Transformer Factory (Creational Pattern)

Factory para criar instâncias de OpenAPI transformers.
"""
import logging

from app.interfaces.openapi_transformer import IOpenAPITransformer
from app.interfaces.llm_provider import ILLMProvider

logger = logging.getLogger(__name__)


class TransformerFactory:
    """
    Factory para criar OpenAPI transformers.
    
    Design Pattern: Factory Method
    """
    
    @staticmethod
    def create(llm_provider: ILLMProvider) -> IOpenAPITransformer:
        """
        Cria instância de transformer com configurações otimizadas.
        
        Args:
            llm_provider: Provider LLM a usar
            
        Returns:
            IOpenAPITransformer: Instância do transformer
        """
        from app.implementations.transformers.llm_semantic_transformer import LLMSemanticTransformer
        from app.configs.settings import llm_generation_settings
        
        transformer = LLMSemanticTransformer(
            llm_provider,
            max_concurrent_requests=llm_generation_settings.llm_max_concurrent_requests,
            enable_parallel_processing=llm_generation_settings.llm_enable_parallel_processing
        )
        logger.debug("✅ Created LLM Semantic Transformer (parallel processing enabled)")
        return transformer

