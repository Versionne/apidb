"""
Import OpenAPI Use Case

Caso de uso para importar especificações OpenAPI de diferentes fontes.
Padrão: Use Case (Application Layer)
"""
import logging
from typing import Dict, Any

from app.interfaces.openapi_fetcher import IOpenAPIFetcher
from app.use_cases.import_openapi.schemas import (
    ImportFromJSONInput,
    ImportFromURLInput,
    ImportFromDomainInput,
    ImportOpenAPIOutput
)

logger = logging.getLogger(__name__)


class ImportOpenAPIUseCase:
    """
    Use Case: Importar OpenAPI de diferentes fontes.
    
    Responsabilidade: Orquestrar importação de OpenAPI
    (JSON direto, URL, ou auto-discovery de domínio)
    """
    
    def __init__(self, fetcher: IOpenAPIFetcher):
        """
        Inicializa o use case.
        
        Args:
            fetcher: Implementação do fetcher (dependency injection)
        """
        self._fetcher = fetcher
    
    async def execute_from_json(self, input_data: ImportFromJSONInput) -> ImportOpenAPIOutput:
        """
        Executa importação de JSON.
        
        Args:
            input_data: Input com dados JSON
            
        Returns:
            ImportOpenAPIOutput: Resultado da importação
        """
        logger.info("📥 Importing OpenAPI from JSON...")
        
        # Parse e valida
        spec = self._fetcher.parse_from_dict(input_data.json_data)
        
        logger.info(f"✅ Successfully imported: {spec.title} v{spec.version}")
        
        return ImportOpenAPIOutput(
            spec=spec,
            source="json",
            integration_name=input_data.integration_name,
            display_name=input_data.display_name,
            categories=input_data.categories
        )
    
    async def execute_from_url(self, input_data: ImportFromURLInput) -> ImportOpenAPIOutput:
        """
        Executa importação de URL.
        
        Args:
            input_data: Input com URL
            
        Returns:
            ImportOpenAPIOutput: Resultado da importação
        """
        logger.info(f"📥 Importing OpenAPI from URL: {input_data.url}")
        
        # Busca via HTTP
        spec = await self._fetcher.fetch_from_url(input_data.url)
        
        logger.info(f"✅ Successfully imported: {spec.title} v{spec.version}")
        
        return ImportOpenAPIOutput(
            spec=spec,
            source="url",
            integration_name=input_data.integration_name,
            display_name=input_data.display_name,
            categories=input_data.categories
        )
    
    async def execute_from_domain(self, input_data: ImportFromDomainInput) -> ImportOpenAPIOutput:
        """
        Executa importação com auto-discovery.
        
        Args:
            input_data: Input com domínio
            
        Returns:
            ImportOpenAPIOutput: Resultado da importação
        """
        logger.info(f"📥 Importing OpenAPI from domain: {input_data.domain}")
        
        # Busca com auto-discovery (tenta 22 endpoints comuns)
        spec = await self._fetcher.fetch_from_domain(input_data.domain)
        
        logger.info(f"✅ Successfully imported: {spec.title} v{spec.version}")
        
        return ImportOpenAPIOutput(
            spec=spec,
            source="domain",
            integration_name=input_data.integration_name,
            display_name=input_data.display_name,
            categories=input_data.categories
        )

