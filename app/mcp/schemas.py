"""
MCP Schemas

Schemas para requisições e respostas do MCP Server.
"""
from typing import Literal, Optional, Any, Dict
from pydantic import BaseModel, Field


class ImportOpenAPIInput(BaseModel):
    """Input para a tool import_openapi do MCP."""
    
    mode: Literal["json", "file", "url", "domain"] = Field(
        ...,
        description="Modo de importação: json (body direto), file (upload), url (URL do OpenAPI), domain (auto-discovery)"
    )
    
    query: Dict[str, Any] = Field(
        ...,
        description="Body da requisição para o endpoint específico"
    )
    
    integration_name: Optional[str] = Field(
        None,
        description="Nome da integração (opcional)"
    )
    
    display_name: Optional[str] = Field(
        None,
        description="Nome de exibição (opcional)"
    )
    
    categories: Optional[list[str]] = Field(
        None,
        description="Categorias da integração (opcional)"
    )
    
    user_id: Optional[str] = Field(
        None,
        description="ID do usuário NextAuth para tracking (opcional)"
    )
    
    class Config:
        json_schema_extra = {
            "examples": [
                {
                    "mode": "json",
                    "query": {
                        "openapi": "3.1.0",
                        "info": {"title": "My API", "version": "1.0.0"},
                        "paths": {"/users": {"get": {"summary": "List users"}}}
                    }
                },
                {
                    "mode": "url",
                    "query": {
                        "url": "https://petstore3.swagger.io/api/v3/openapi.json"
                    }
                },
                {
                    "mode": "domain",
                    "query": {
                        "domain": "https://api.example.com"
                    }
                }
            ]
        }


class ImportOpenAPIOutput(BaseModel):
    """
    Output da tool import_openapi do MCP.
    
    Suporta dois modos:
    - Síncrono: Retorna yaml_content diretamente
    - Assíncrono: Retorna job_id para acompanhamento via Kafka
    """
    
    success: bool
    message: str = "OpenAPI importado e transformado com sucesso"
    
    # Campos para modo síncrono (opcionais quando async)
    integration_name: Optional[str] = None
    yaml_content: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    
    # Campos para modo assíncrono (opcionais quando sync)
    async_mode: Optional[bool] = Field(None, alias="async")
    job_id: Optional[str] = None
    status: Optional[str] = None
    
    class Config:
        populate_by_name = True

