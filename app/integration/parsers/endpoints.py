"""
Endpoints Parser

Parser para outputs de extração de endpoints.
"""

import logging
from typing import Any, Dict, List, Literal, Optional, TYPE_CHECKING

from pydantic import BaseModel, Field, field_validator

from app.integration.parsers.base import BaseOutputParser

if TYPE_CHECKING:
    from app.utils.prompt_loader import PromptLoader

logger = logging.getLogger(__name__)


class PaginationConfig(BaseModel):
    """Configuração de paginação."""

    type: Literal["offset", "cursor", "page", "none"] = "offset"
    page_param: str = "page"
    page_size_param: str = "limit"
    default_page_size: int = 100
    max_page_size: Optional[int] = None

    # Para cursor pagination
    cursor_param: Optional[str] = None
    cursor_response_field: Optional[str] = None


class IncrementalConfig(BaseModel):
    """Configuração de sincronização incremental."""

    type: Literal["date_range", "cursor", "none"] = "none"

    # Para date_range
    date_field: Optional[str] = None
    date_format: Optional[str] = None  # ISO8601, timestamp, etc
    start_date_param: Optional[str] = None
    end_date_param: Optional[str] = None

    # Para cursor
    cursor_field: Optional[str] = None
    cursor_param: Optional[str] = None


class SchemaProperty(BaseModel):
    """Propriedade do schema de resposta."""

    type: str = "string"
    description: Optional[str] = None
    format: Optional[str] = None
    example: Optional[Any] = None
    nullable: bool = False


class EndpointOutput(BaseModel):
    """Output estruturado de um endpoint."""

    path: str
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"]
    summary: Optional[str] = None
    description: Optional[str] = None

    # Configurações de sincronização
    pagination: Optional[PaginationConfig] = None
    incremental: Optional[IncrementalConfig] = None

    # Response
    response_key: Optional[str] = None  # Ex: "data", "items", "results"
    response_type: Literal["array", "object"] = "array"

    # Schema
    pk: str = "id"
    schema_properties: Dict[str, Dict[str, Any]] = Field(default_factory=dict)

    # Metadata
    tags: List[str] = Field(default_factory=list)
    operation_id: Optional[str] = None
    confidence: float = 0.8

    # Parâmetros
    path_params: List[str] = Field(default_factory=list)
    query_params: List[Dict[str, Any]] = Field(default_factory=list)
    required_headers: List[str] = Field(default_factory=list)

    @field_validator('path')
    @classmethod
    def validate_path(cls, v: str) -> str:
        """Garante que path começa com /."""
        if not v.startswith('/'):
            return '/' + v
        return v

    @field_validator('method')
    @classmethod
    def validate_method(cls, v: str) -> str:
        """Normaliza método HTTP."""
        return v.upper()

    def extract_path_params(self) -> List[str]:
        """Extrai parâmetros do path."""
        import re
        return re.findall(r'\{(\w+)\}', self.path)

    def is_list_endpoint(self) -> bool:
        """Verifica se é um endpoint de listagem."""
        return (
            self.method == "GET" and
            self.response_type == "array" and
            not self.extract_path_params()
        )

    def is_detail_endpoint(self) -> bool:
        """Verifica se é um endpoint de detalhe."""
        return (
            self.method == "GET" and
            self.response_type == "object" and
            bool(self.extract_path_params())
        )


class EndpointsOutput(BaseModel):
    """Output da extração de múltiplos endpoints."""

    endpoints: List[EndpointOutput]
    total_found: int
    extraction_complete: bool = True
    notes: Optional[str] = None

    # Metadados
    base_url_detected: Optional[str] = None
    common_tags: List[str] = Field(default_factory=list)

    def get_list_endpoints(self) -> List[EndpointOutput]:
        """Retorna endpoints de listagem (bons para sync)."""
        return [ep for ep in self.endpoints if ep.is_list_endpoint()]

    def get_by_tag(self, tag: str) -> List[EndpointOutput]:
        """Retorna endpoints por tag."""
        return [ep for ep in self.endpoints if tag in ep.tags]


class EndpointOutputParser(BaseOutputParser[EndpointsOutput]):
    """Parser para output de endpoints do LLM."""

    output_model = EndpointsOutput

    def __init__(self, prompt_loader: Optional["PromptLoader"] = None):
        """
        Inicializa o parser.

        Args:
            prompt_loader: Loader de prompts para carregar templates.
        """
        self.prompt_loader = prompt_loader

    def get_format_instructions(self) -> str:
        """Retorna instruções detalhadas para extração de endpoints."""
        # Tentar carregar do arquivo
        if self.prompt_loader:
            try:
                return self.prompt_loader.load("endpoints_format")
            except FileNotFoundError:
                logger.warning("endpoints_format.md não encontrado, usando fallback")

        # Fallback inline
        return """
Extraia os endpoints no formato JSON:

```json
{
    "endpoints": [
        {
            "path": "/users",
            "method": "GET",
            "summary": "Lista todos os usuários",
            "description": "Retorna lista paginada de usuários ativos",
            "pagination": {
                "type": "offset",
                "page_param": "page",
                "page_size_param": "per_page",
                "default_page_size": 50
            },
            "incremental": {
                "type": "date_range",
                "date_field": "updated_at",
                "start_date_param": "updated_since",
                "end_date_param": "updated_until"
            },
            "response_key": "data",
            "response_type": "array",
            "pk": "id",
            "schema_properties": {
                "id": {"type": "integer", "description": "ID único do usuário"},
                "name": {"type": "string", "description": "Nome completo"},
                "email": {"type": "string", "format": "email"},
                "created_at": {"type": "string", "format": "date-time"}
            },
            "tags": ["users"],
            "path_params": [],
            "query_params": [
                {"name": "page", "type": "integer", "required": false},
                {"name": "per_page", "type": "integer", "required": false}
            ],
            "confidence": 0.9
        },
        {
            "path": "/users/{id}",
            "method": "GET",
            "summary": "Busca usuário por ID",
            "description": "Retorna detalhes de um usuário específico",
            "pagination": null,
            "incremental": null,
            "response_key": null,
            "response_type": "object",
            "pk": "id",
            "schema_properties": {
                "id": {"type": "integer"},
                "name": {"type": "string"},
                "email": {"type": "string", "format": "email"}
            },
            "tags": ["users"],
            "path_params": ["id"],
            "query_params": [],
            "confidence": 0.95
        }
    ],
    "total_found": 15,
    "extraction_complete": true,
    "notes": "API bem documentada. Alguns endpoints internos foram ignorados.",
    "common_tags": ["users", "products", "orders"]
}
```

REGRAS DE EXTRAÇÃO:

1. PAGINATION - Detecte o tipo:
   - "offset": usa page/limit ou skip/take
   - "cursor": usa cursor/after/before
   - "page": usa page/per_page
   - "none": sem paginação

2. INCREMENTAL - Detecte se suporta sync incremental:
   - "date_range": filtro por data (updated_at, modified_since)
   - "cursor": cursor para mudanças incrementais
   - "none": não suporta

3. RESPONSE_KEY - Identifique onde estão os dados:
   - "data", "items", "results", "records"
   - null se resposta é direta (sem wrapper)

4. PK (Primary Key) - Identifique o campo único:
   - Geralmente "id", "uuid", "code"
   - Use o campo que identifica unicamente o registro

5. SCHEMA_PROPERTIES - Extraia campos da resposta:
   - Tipos: string, integer, number, boolean, array, object
   - Formatos: date, date-time, email, uri, uuid

6. CONFIDENCE (0.0-1.0):
   - 0.9+: Endpoint documentado com exemplos
   - 0.7-0.9: Endpoint documentado sem exemplos
   - 0.5-0.7: Endpoint inferido
"""

    def parse_from_swagger(self, swagger: Dict[str, Any]) -> EndpointsOutput:
        """
        Parsing determinístico de Swagger/OpenAPI - sem LLM.

        Args:
            swagger: Objeto Swagger/OpenAPI parseado

        Returns:
            EndpointsOutput com endpoints extraídos
        """
        endpoints = []
        all_tags = set()

        paths = swagger.get("paths", {})

        for path, methods in paths.items():
            for method, details in methods.items():
                if method.upper() not in ["GET", "POST", "PUT", "PATCH", "DELETE"]:
                    continue

                # Tags
                tags = details.get("tags", [])
                all_tags.update(tags)

                # Parâmetros
                parameters = details.get("parameters", [])
                path_params = [p["name"] for p in parameters if p.get("in") == "path"]
                query_params = [
                    {
                        "name": p["name"],
                        "type": p.get("schema", {}).get("type", "string"),
                        "required": p.get("required", False)
                    }
                    for p in parameters if p.get("in") == "query"
                ]

                # Response schema
                responses = details.get("responses", {})
                schema_properties = {}
                response_key = None
                response_type = "object"

                success_response = responses.get("200") or responses.get("201")
                if success_response:
                    content = success_response.get("content", {})
                    json_content = content.get("application/json", {})
                    schema = json_content.get("schema", {})

                    # Detectar wrapper (data, items, etc)
                    if "properties" in schema:
                        for key in ["data", "items", "results", "records"]:
                            if key in schema["properties"]:
                                response_key = key
                                inner_schema = schema["properties"][key]
                                if inner_schema.get("type") == "array":
                                    response_type = "array"
                                    items = inner_schema.get("items", {})
                                    if "$ref" in items:
                                        # Resolver referência
                                        ref_name = items["$ref"].split("/")[-1]
                                        ref_schema = swagger.get("components", {}).get("schemas", {}).get(ref_name, {})
                                        schema_properties = ref_schema.get("properties", {})
                                break

                    if not schema_properties and "properties" in schema:
                        schema_properties = schema["properties"]

                # Detectar paginação
                pagination = self._detect_pagination(query_params, details)

                # Detectar incremental
                incremental = self._detect_incremental(query_params, schema_properties)

                # Detectar PK
                pk = self._detect_pk(schema_properties, path)

                endpoint = EndpointOutput(
                    path=path,
                    method=method.upper(),
                    summary=details.get("summary"),
                    description=details.get("description"),
                    pagination=pagination,
                    incremental=incremental,
                    response_key=response_key,
                    response_type=response_type,
                    pk=pk,
                    schema_properties=schema_properties,
                    tags=tags,
                    operation_id=details.get("operationId"),
                    path_params=path_params,
                    query_params=query_params,
                    confidence=0.95  # Alta confiança para Swagger
                )

                endpoints.append(endpoint)

        return EndpointsOutput(
            endpoints=endpoints,
            total_found=len(endpoints),
            extraction_complete=True,
            common_tags=list(all_tags)
        )

    def _detect_pagination(
        self,
        query_params: List[Dict],
        operation: Dict
    ) -> Optional[PaginationConfig]:
        """Detecta configuração de paginação."""
        param_names = [p["name"].lower() for p in query_params]

        # Offset pagination
        if "page" in param_names or "offset" in param_names:
            page_param = "page" if "page" in param_names else "offset"
            size_param = next(
                (p for p in ["limit", "per_page", "page_size", "size", "take"]
                 if p in param_names),
                "limit"
            )
            return PaginationConfig(
                type="offset",
                page_param=page_param,
                page_size_param=size_param
            )

        # Cursor pagination
        if any(p in param_names for p in ["cursor", "after", "before"]):
            cursor_param = next(
                (p for p in ["cursor", "after"] if p in param_names),
                "cursor"
            )
            return PaginationConfig(
                type="cursor",
                cursor_param=cursor_param
            )

        return None

    def _detect_incremental(
        self,
        query_params: List[Dict],
        schema: Dict
    ) -> Optional[IncrementalConfig]:
        """Detecta suporte a sync incremental."""
        param_names = [p["name"].lower() for p in query_params]

        # Date range
        date_params = ["updated_since", "modified_since", "since", "from_date", "updated_at"]
        for dp in date_params:
            if dp in param_names:
                return IncrementalConfig(
                    type="date_range",
                    start_date_param=dp,
                    date_field="updated_at"
                )

        # Verificar se schema tem campo de data
        date_fields = ["updated_at", "modified_at", "last_modified", "updated"]
        for field in date_fields:
            if field in schema:
                return IncrementalConfig(
                    type="date_range",
                    date_field=field
                )

        return IncrementalConfig(type="none")

    def _detect_pk(self, schema: Dict, path: str) -> str:
        """Detecta primary key."""
        # Prioridade para campos conhecidos
        pk_candidates = ["id", "uuid", "code", "_id", "key"]

        for pk in pk_candidates:
            if pk in schema:
                return pk

        # Extrair do path se tiver parâmetro
        import re
        match = re.search(r'\{(\w+)\}', path)
        if match:
            param = match.group(1)
            if param in schema:
                return param

        return "id"
