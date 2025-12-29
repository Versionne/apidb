"""
Constantes da Aplicação

Valores fixos usados em todo o sistema.
"""
from typing import Literal

# Log Levels
LogLevelLiteral = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

# OpenAPI Common Endpoints para Auto-discovery
COMMON_OPENAPI_ENDPOINTS = [
    # OpenAPI 3.x - JSON (mais comuns primeiro)
    "/openapi.json",
    "/v1/openapi.json",
    "/v2/openapi.json",
    "/v3/openapi.json",
    "/api/openapi.json",
    "/api/v1/openapi.json",
    "/api/v2/openapi.json",
    "/api/v3/openapi.json",
    "/docs/openapi.json",
    "/.well-known/openapi.json",
    
    # OpenAPI 3.x - YAML
    "/openapi.yaml",
    "/openapi.yml",
    
    # Swagger 2.0 - JSON
    "/swagger.json",
    "/api/swagger.json",
    "/docs/swagger.json",
    
    # Swagger 2.0 - YAML
    "/swagger.yaml",
    "/swagger.yml",
    
    # API Docs variations
    "/api-docs",
    "/api-docs/swagger.json",
    "/v1/api-docs",
    "/v2/api-docs",
    "/v3/api-docs",
]

# LLM Models
ANTHROPIC_MODELS = [
    "claude-3-5-sonnet-20241022",
    "claude-3-opus-20240229",
    "claude-3-sonnet-20240229",
    "claude-3-haiku-20240307",
]

OPENAI_MODELS = [
    "gpt-4o",
    "gpt-4o-mini",
    "gpt-4-turbo-preview",
    "gpt-4-turbo",
    "gpt-4",
    "gpt-3.5-turbo",
]

# Auth Modes
AUTH_MODES = ["apikey", "oauth2", "basic", "bearer", "none"]

# Pagination Types
PAGINATION_TYPES = ["offset", "cursor", "page", "none"]

# Incremental Sync Types
INCREMENTAL_TYPES = ["datetime", "integer", "version", "none"]

