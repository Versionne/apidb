"""
Import OpenAPI Use Case - Schemas

Schemas específicos para o use case de importação OpenAPI.
"""
from typing import Optional, List
from pydantic import BaseModel, Field

from app.domains.openapi_spec import OpenAPISpec


class ImportOpenAPIInput(BaseModel):
    """Input para importação OpenAPI."""
    integration_name: Optional[str] = Field(None, description="Nome da integração")
    display_name: Optional[str] = Field(None, description="Nome de display")
    categories: Optional[List[str]] = Field(default_factory=list, description="Categorias")


class ImportFromJSONInput(ImportOpenAPIInput):
    """Input específico para importação de JSON."""
    json_data: dict = Field(..., description="Dicionário com especificação OpenAPI")


class ImportFromURLInput(ImportOpenAPIInput):
    """Input específico para importação de URL."""
    url: str = Field(..., description="URL completa do OpenAPI")


class ImportFromDomainInput(ImportOpenAPIInput):
    """Input específico para importação com auto-discovery."""
    domain: str = Field(..., description="Domínio base para auto-discovery")


class ImportOpenAPIOutput(BaseModel):
    """Output da importação OpenAPI."""
    spec: OpenAPISpec
    source: str  # 'json', 'url', 'domain'
    integration_name: Optional[str] = None
    display_name: Optional[str] = None
    categories: List[str] = Field(default_factory=list)
    
    class Config:
        arbitrary_types_allowed = True

