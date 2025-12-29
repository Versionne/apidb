"""
Extraction Parser

Parser para outputs de extração automática pelo LLM.
"""

import json
import logging
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from pydantic import BaseModel, Field, field_validator

from app.integration.parsers.base import BaseOutputParser, ParseResult

if TYPE_CHECKING:
    from app.utils.prompt_loader import PromptLoader

logger = logging.getLogger(__name__)


class ExtractedField(BaseModel):
    """Campo extraído com confiança."""

    value: Any
    confidence: float = Field(..., ge=0.0, le=1.0)
    source: str = "extracted"
    evidence: Optional[str] = None

    def is_confident(self, threshold: float = 0.7) -> bool:
        """Verifica se tem confiança suficiente."""
        return self.confidence >= threshold


class EndpointPreview(BaseModel):
    """Preview de um endpoint extraído."""

    method: str
    path: str
    summary: Optional[str] = None


class ExtractionOutput(BaseModel):
    """Output da extração automática pelo LLM."""

    # Campos principais
    base_url: Optional[ExtractedField] = None
    auth_mode: Optional[ExtractedField] = None
    auth_params: Optional[ExtractedField] = None
    auth_in: Optional[ExtractedField] = None
    categories: Optional[ExtractedField] = None
    request_limits: Optional[ExtractedField] = None

    # Endpoints
    endpoints_found: int = 0
    endpoints_preview: List[EndpointPreview] = Field(default_factory=list)

    # Metadata
    extraction_notes: Optional[str] = None
    source_type: Optional[str] = None  # "swagger", "openapi", "html", "pdf"

    @field_validator('auth_mode')
    @classmethod
    def validate_auth_mode(cls, v: Optional[ExtractedField]) -> Optional[ExtractedField]:
        """Valida que auth_mode é um valor conhecido."""
        if v is None:
            return None

        valid_modes = ["OAUTH2", "OAUTH1", "API_KEY", "BASIC_AUTH", "BEARER", "NONE"]

        if v.value and v.value.upper() not in valid_modes:
            # Tentar mapear variações
            mapping = {
                "OAUTH": "OAUTH2",
                "KEY": "API_KEY",
                "APIKEY": "API_KEY",
                "API-KEY": "API_KEY",
                "BASIC": "BASIC_AUTH",
                "JWT": "BEARER",
                "TOKEN": "BEARER",
            }

            normalized = v.value.upper().replace(" ", "").replace("_", "")
            if normalized in mapping:
                v.value = mapping[normalized]

        return v

    def get_confident_fields(self, threshold: float = 0.7) -> Dict[str, Any]:
        """Retorna apenas campos com confiança suficiente."""
        confident = {}

        for field_name in ["base_url", "auth_mode", "auth_params", "auth_in", "categories", "request_limits"]:
            field = getattr(self, field_name)
            if field and isinstance(field, ExtractedField):
                if field.is_confident(threshold):
                    confident[field_name] = field.value

        return confident

    def get_low_confidence_fields(self, threshold: float = 0.7) -> List[str]:
        """Retorna campos que precisam de clarificação."""
        low_confidence = []

        for field_name in ["base_url", "auth_mode", "auth_params", "auth_in"]:
            field = getattr(self, field_name)
            if field is None:
                low_confidence.append(field_name)
            elif isinstance(field, ExtractedField) and not field.is_confident(threshold):
                low_confidence.append(field_name)

        return low_confidence


class ExtractionOutputParser(BaseOutputParser[ExtractionOutput]):
    """Parser para output de extração do LLM."""

    output_model = ExtractionOutput

    def __init__(self, prompt_loader: Optional["PromptLoader"] = None):
        """
        Inicializa o parser.

        Args:
            prompt_loader: Loader de prompts para carregar templates.
        """
        self.prompt_loader = prompt_loader

    def get_format_instructions(self) -> str:
        """Retorna instruções detalhadas para extração."""
        # Tentar carregar do arquivo
        if self.prompt_loader:
            try:
                return self.prompt_loader.load("extraction_format")
            except FileNotFoundError:
                logger.warning("extraction_format.md não encontrado, usando fallback")

        # Fallback inline
        return """
Analise a documentação e extraia as informações no formato JSON:

```json
{
    "base_url": {
        "value": "https://api.exemplo.com/v1",
        "confidence": 0.95,
        "evidence": "Encontrado em: 'Base URL: https://api.exemplo.com/v1'"
    },
    "auth_mode": {
        "value": "API_KEY",
        "confidence": 0.8,
        "evidence": "Documentação menciona 'X-API-Key header'"
    },
    "auth_params": {
        "value": {"header_name": "X-API-Key", "param_name": "api_key"},
        "confidence": 0.8,
        "evidence": "Header X-API-Key mencionado na seção de autenticação"
    },
    "auth_in": {
        "value": "header",
        "confidence": 0.9,
        "evidence": "API Key é enviada no header"
    },
    "categories": {
        "value": ["finance", "erp"],
        "confidence": 0.7,
        "evidence": "Sistema de gestão financeira"
    },
    "request_limits": {
        "value": {"requests_per_second": 10, "requests_per_minute": 100},
        "confidence": 0.6,
        "evidence": "Rate limit mencionado: 10 req/s"
    },
    "endpoints_found": 15,
    "endpoints_preview": [
        {"method": "GET", "path": "/users", "summary": "Lista usuários"},
        {"method": "POST", "path": "/users", "summary": "Cria usuário"},
        {"method": "GET", "path": "/users/{id}", "summary": "Busca usuário por ID"}
    ],
    "extraction_notes": "Documentação bem estruturada, alta confiança geral",
    "source_type": "swagger"
}
```

REGRAS DE CONFIANÇA:
- 0.9-1.0: Valor explícito e claro na documentação
- 0.7-0.9: Valor inferido com alta certeza
- 0.5-0.7: Valor inferido com incerteza
- 0.0-0.5: Valor incerto ou ausente

VALORES VÁLIDOS PARA auth_mode:
- OAUTH2, OAUTH1, API_KEY, BASIC_AUTH, BEARER, NONE

VALORES VÁLIDOS PARA auth_in:
- header, query, body

IMPORTANTE:
- Seja conservador na confiança
- Inclua evidence com trechos exatos da documentação
- endpoints_preview deve ter no máximo 5 exemplos
- Se não encontrar um campo, omita ou use null
"""

    def parse_swagger(self, swagger: Dict[str, Any]) -> ExtractionOutput:
        """
        Parsing determinístico de Swagger/OpenAPI - sem LLM.

        Args:
            swagger: Objeto Swagger/OpenAPI parseado

        Returns:
            ExtractionOutput com dados extraídos
        """
        result = ExtractionOutput(source_type="swagger")

        # Base URL
        if "servers" in swagger and swagger["servers"]:
            result.base_url = ExtractedField(
                value=swagger["servers"][0].get("url"),
                confidence=1.0,
                source="swagger_servers",
                evidence="Campo 'servers' do OpenAPI"
            )
        elif "host" in swagger:  # Swagger 2.0
            scheme = swagger.get("schemes", ["https"])[0]
            base_path = swagger.get("basePath", "")
            result.base_url = ExtractedField(
                value=f"{scheme}://{swagger['host']}{base_path}",
                confidence=1.0,
                source="swagger_host",
                evidence="Campos 'host' e 'basePath' do Swagger"
            )

        # Auth
        security_schemes = {}
        if "components" in swagger and "securitySchemes" in swagger["components"]:
            security_schemes = swagger["components"]["securitySchemes"]
        elif "securityDefinitions" in swagger:  # Swagger 2.0
            security_schemes = swagger["securityDefinitions"]

        if security_schemes:
            auth_mode, auth_params, auth_in = self._extract_auth(security_schemes)
            result.auth_mode = ExtractedField(
                value=auth_mode,
                confidence=0.95,
                source="swagger_security",
                evidence=f"SecuritySchemes: {list(security_schemes.keys())}"
            )
            result.auth_params = ExtractedField(
                value=auth_params,
                confidence=0.9,
                source="swagger_security"
            )
            result.auth_in = ExtractedField(
                value=auth_in,
                confidence=0.9,
                source="swagger_security"
            )

        # Endpoints
        endpoints = []
        for path, methods in swagger.get("paths", {}).items():
            for method, details in methods.items():
                if method.upper() in ["GET", "POST", "PUT", "PATCH", "DELETE"]:
                    endpoints.append(EndpointPreview(
                        method=method.upper(),
                        path=path,
                        summary=details.get("summary")
                    ))

        result.endpoints_found = len(endpoints)
        result.endpoints_preview = endpoints[:5]  # Primeiros 5

        return result

    def _extract_auth(self, security_schemes: Dict) -> tuple[str, Dict, str]:
        """Extrai informações de autenticação dos security schemes."""
        auth_mode = "NONE"
        auth_params = {}
        auth_in = "header"

        for name, scheme in security_schemes.items():
            scheme_type = scheme.get("type", "").lower()

            if scheme_type == "apikey":
                auth_mode = "API_KEY"
                auth_in = scheme.get("in", "header")
                auth_params = {"name": scheme.get("name", "X-API-Key")}
                break

            elif scheme_type == "http":
                http_scheme = scheme.get("scheme", "").lower()
                if http_scheme == "bearer":
                    auth_mode = "BEARER"
                    auth_params = {"format": scheme.get("bearerFormat", "JWT")}
                elif http_scheme == "basic":
                    auth_mode = "BASIC_AUTH"

            elif scheme_type == "oauth2":
                auth_mode = "OAUTH2"
                flows = scheme.get("flows", {})
                if flows:
                    flow_type = list(flows.keys())[0]
                    flow = flows[flow_type]
                    auth_params = {
                        "flow_type": flow_type,
                        "authorization_url": flow.get("authorizationUrl"),
                        "token_url": flow.get("tokenUrl"),
                        "scopes": list(flow.get("scopes", {}).keys())
                    }

        return auth_mode, auth_params, auth_in
