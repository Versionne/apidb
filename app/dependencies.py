"""
Dependencies (Dependency Injection)

Gerencia injeção de dependências com FastAPI Depends.
Design Pattern: Dependency Injection
"""
import logging
from functools import lru_cache

from app.factories.llm_factory import LLMFactory
from app.factories.fetcher_factory import FetcherFactory
from app.factories.transformer_factory import TransformerFactory
from app.commons.openapi_processor.processor import OpenAPIProcessor
from app.use_cases.import_openapi.use_case import ImportOpenAPIUseCase
from app.use_cases.transform_openapi.use_case import TransformOpenAPIUseCase

logger = logging.getLogger(__name__)


@lru_cache()
def get_openapi_processor() -> OpenAPIProcessor:
    """
    Dependency Injection para OpenAPIProcessor.
    
    Usa @lru_cache para criar instância única (Singleton).
    FastAPI irá injetar esta dependência automaticamente.
    
    Fluxo de criação:
    1. Cria providers (LLM, Fetcher, Transformer) via Factories
    2. Cria Use Cases (Import, Transform)
    3. Cria Processor que orquestra os Use Cases
    
    Returns:
        OpenAPIProcessor: Instância do processor
    """
    logger.debug("🏭 Creating OpenAPI Processor dependencies...")
    
    # Factory Pattern: cria providers
    llm_provider = LLMFactory.create()
    fetcher = FetcherFactory.create()
    transformer = TransformerFactory.create(llm_provider)
    
    # Cria Use Cases
    import_use_case = ImportOpenAPIUseCase(fetcher=fetcher)
    transform_use_case = TransformOpenAPIUseCase(transformer=transformer)
    
    # Cria Processor (Composite Pattern)
    processor = OpenAPIProcessor(
        import_use_case=import_use_case,
        transform_use_case=transform_use_case
    )
    
    logger.debug("✅ OpenAPI Processor dependencies ready")
    return processor


def reset_processor_cache():
    """Limpa cache do processor (útil para testes)."""
    get_openapi_processor.cache_clear()
