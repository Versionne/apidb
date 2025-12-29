"""
Interface: OpenAPI Fetcher (Abstração)

Define o contrato para buscar especificações OpenAPI.
Repository Pattern: abstrai a fonte de dados.
"""
from abc import ABC, abstractmethod
from typing import Dict, Any

from app.domains.openapi_spec import OpenAPISpec


class IOpenAPIFetcher(ABC):
    """
    Interface abstrata para buscar especificações OpenAPI.
    
    Implementações: HTTPOpenAPIFetcher
    Design Pattern: Repository
    """
    
    @abstractmethod
    async def fetch_from_url(self, url: str) -> OpenAPISpec:
        """
        Busca OpenAPI de uma URL específica.
        
        Args:
            url: URL completa do OpenAPI
            
        Returns:
            OpenAPISpec entity
            
        Raises:
            OpenAPIFetchException: Se falhar ao buscar
        """
        pass
    
    @abstractmethod
    async def fetch_from_domain(self, domain: str) -> OpenAPISpec:
        """
        Busca OpenAPI com auto-discovery.
        
        Args:
            domain: Domínio base (ex: https://api.example.com)
            
        Returns:
            OpenAPISpec entity
            
        Raises:
            OpenAPINotFoundException: Se não encontrar
        """
        pass
    
    @abstractmethod
    def parse_from_dict(self, data: Dict[str, Any]) -> OpenAPISpec:
        """
        Parseia OpenAPI de dicionário.
        
        Args:
            data: Dicionário com OpenAPI
            
        Returns:
            OpenAPISpec entity
            
        Raises:
            InvalidOpenAPISpecException: Se inválido
        """
        pass

