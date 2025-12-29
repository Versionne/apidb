"""
Fetcher Factory (Creational Pattern)

Factory para criar instâncias de OpenAPI fetchers.
"""
import logging

from app.interfaces.openapi_fetcher import IOpenAPIFetcher
from app.configs.settings import http_settings

logger = logging.getLogger(__name__)


class FetcherFactory:
    """
    Factory para criar OpenAPI fetchers.
    
    Design Pattern: Factory Method
    """
    
    @staticmethod
    def create() -> IOpenAPIFetcher:
        """
        Cria instância de OpenAPI fetcher.
        
        Returns:
            IOpenAPIFetcher: Instância do fetcher
        """
        from app.implementations.fetchers.http_openapi_fetcher import HTTPOpenAPIFetcher
        
        fetcher = HTTPOpenAPIFetcher(timeout=http_settings.http_timeout)
        logger.debug("✅ Created HTTP OpenAPI fetcher")
        return fetcher

