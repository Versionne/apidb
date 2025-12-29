"""
Schemas Comuns (Pydantic)

DTOs e modelos de dados compartilhados.
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, model_validator


# Request Models
class OpenAPIImportRequest(BaseModel):
    """Base para requests de importação."""
    integration_name: Optional[str] = Field(None, description="Nome da integração")
    display_name: Optional[str] = Field(None, description="Nome de display")
    categories: Optional[List[str]] = Field(None, description="Categorias")
    user_id: Optional[str] = Field(None, description="ID do usuário NextAuth para tracking")


class ImportFromJSONRequest(OpenAPIImportRequest):
    """Request para importar OpenAPI de JSON."""
    
    # Campos dinâmicos para a especificação OpenAPI
    openapi: Optional[str] = None
    swagger: Optional[str] = None
    info: Optional[Dict[str, Any]] = None
    paths: Optional[Dict[str, Any]] = None
    
    @model_validator(mode='before')
    def validate_openapi_spec(cls, values):
        """Valida que contém campos OpenAPI obrigatórios."""
        if isinstance(values, dict):
            has_openapi = 'openapi' in values or 'swagger' in values
            has_info = 'info' in values
            
            if not has_openapi:
                raise ValueError("Must contain 'openapi' or 'swagger' field")
            if not has_info:
                raise ValueError("Must contain 'info' field")
        
        return values
    
    def get_openapi_spec(self) -> Dict[str, Any]:
        """Extrai a especificação OpenAPI completa."""
        exclude_fields = {'integration_name', 'display_name', 'categories', 'user_id'}
        return {k: v for k, v in self.model_dump().items() if k not in exclude_fields and v is not None}
    
    class Config:
        extra = 'allow'
        json_schema_extra = {
            "example": {
                "openapi": "3.1.0",
                "info": {
                    "title": "My API",
                    "version": "1.0.0",
                    "description": "API de exemplo"
                },
                "servers": [
                    {
                        "url": "https://api.example.com"
                    }
                ],
                "paths": {
                    "/users": {
                        "get": {
                            "summary": "Listar usuários",
                            "description": "Retorna lista de usuários",
                            "parameters": [
                                {
                                    "name": "page",
                                    "in": "query",
                                    "schema": {
                                        "type": "integer",
                                        "default": 1
                                    }
                                }
                            ],
                            "responses": {
                                "200": {
                                    "description": "Lista de usuários"
                                }
                            }
                        }
                    },
                    "/users/{id}": {
                        "get": {
                            "summary": "Buscar usuário",
                            "parameters": [
                                {
                                    "name": "id",
                                    "in": "path",
                                    "required": True,
                                    "schema": {
                                        "type": "string"
                                    }
                                }
                            ],
                            "responses": {
                                "200": {
                                    "description": "Dados do usuário"
                                }
                            }
                        }
                    }
                },
                "components": {
                    "securitySchemes": {
                        "bearerAuth": {
                            "type": "http",
                            "scheme": "bearer"
                        }
                    }
                }
            }
        }


class ImportFromURLRequest(OpenAPIImportRequest):
    """Request para importar OpenAPI de URL."""
    url: str = Field(
        ..., 
        description="URL completa do OpenAPI",
        examples=["https://petstore3.swagger.io/api/v3/openapi.json"]
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "url": "https://petstore3.swagger.io/api/v3/openapi.json"
            }
        }


class ImportFromDomainRequest(OpenAPIImportRequest):
    """Request para importar OpenAPI com auto-discovery."""
    domain: str = Field(
        ..., 
        description="Domínio base (o sistema tentará encontrar o OpenAPI automaticamente)",
        examples=["https://api.example.com"]
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "domain": "https://api.example.com"
            }
        }


# Response Models
class TransformationResult(BaseModel):
    """
    Resultado de transformação.
    
    Suporta dois modos:
    - Síncrono: Retorna yaml_content diretamente
    - Assíncrono: Retorna job_id para acompanhamento via Kafka
    """
    success: bool
    
    # Campos para modo síncrono (opcionais quando async)
    integration_name: Optional[str] = None
    yaml_content: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    
    # Campos para modo assíncrono (opcionais quando sync)
    async_mode: Optional[bool] = Field(None, alias="async")
    job_id: Optional[str] = None
    status: Optional[str] = None
    message: Optional[str] = None
    
    class Config:
        populate_by_name = True
        json_schema_extra = {
            "example": {
                "success": True,
                "integration_name": "my_api",
                "yaml_content": "my_api:\n  display_name: My API\n  description: API de exemplo\n  categories:\n  - integration\n  auth_mode: BEARER\n  proxy:\n    base_url: https://api.example.com\n  syncs:\n    /users:\n      get:\n        name: list_users\n        summary: Listar usuários\n        pagination:\n          enabled: true\n          page_param: page\n",
                "metadata": {
                    "version": "3.1.0",
                    "title": "My API",
                    "base_url": "https://api.example.com",
                    "auth_mode": "BEARER",
                    "endpoints_count": 2,
                    "saved_to_file": True,
                    "file_path": "yaml/my_api.yaml"
                }
            }
        }


class ErrorResponse(BaseModel):
    """Resposta de erro padronizada."""
    error: str
    detail: str
    status_code: int
    
    class Config:
        json_schema_extra = {
            "example": {
                "error": "ValidationError",
                "detail": "Must contain 'openapi' or 'swagger' field",
                "status_code": 400
            }
        }

