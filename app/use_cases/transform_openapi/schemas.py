"""
Transform OpenAPI Use Case - Schemas

Schemas específicos para o use case de transformação semântica.
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

from app.domains.openapi_spec import OpenAPISpec
from app.domains.custom_integration_spec import CustomIntegrationSpec


class TransformOpenAPIInput(BaseModel):
    """Input para transformação OpenAPI."""
    spec: OpenAPISpec
    integration_name: Optional[str] = Field(None, description="Nome da integração")
    display_name: Optional[str] = Field(None, description="Nome de display")
    categories: List[str] = Field(default_factory=list, description="Categorias")
    output_format: str = Field(default="yaml", description="Formato de saída")
    user_id: Optional[str] = Field(None, description="ID do usuário para tracking no Qdrant")
    
    class Config:
        arbitrary_types_allowed = True


class TransformOpenAPIOutput(BaseModel):
    """Output da transformação OpenAPI."""
    success: bool
    integration_name: str
    yaml_content: str
    metadata: Dict[str, Any]
    custom_spec: Optional[CustomIntegrationSpec] = None
    
    class Config:
        arbitrary_types_allowed = True

