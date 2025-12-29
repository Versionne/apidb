"""
Integration State Module

Estado centralizado e tipado do pipeline de integração.
"""

from enum import Enum
from typing import Any, Dict, List, Optional
from datetime import datetime
from pydantic import BaseModel, Field
import uuid


class PipelineStep(str, Enum):
    """Etapas do pipeline de integração."""

    IDENTIFICATION = "identification"      # 1. Nome, descrição, logo
    IMPORT = "import"                      # 2. Upload/URL da documentação
    EXTRACTION = "extraction"              # 3. Extração automática
    CLARIFICATION = "clarification"        # 4. Chat para campos ambíguos
    ENDPOINTS_DISCOVERY = "endpoints"      # 5. Descoberta de endpoints
    ENDPOINT_DETAILS = "endpoint_details"  # 6. Detalhes por endpoint
    REVIEW = "review"                      # 7. Revisão e edição
    EXPORT = "export"                      # 8. Exportação
    VALIDATION = "validation"              # 9. Validação final
    COMPLETED = "completed"                # Pipeline concluído


class AuthMode(str, Enum):
    """Modos de autenticação suportados."""

    OAUTH2 = "OAUTH2"
    OAUTH1 = "OAUTH1"
    API_KEY = "API_KEY"
    BASIC_AUTH = "BASIC_AUTH"
    BEARER = "BEARER"
    NONE = "NONE"


class AuthIn(str, Enum):
    """Localização do token de autenticação."""

    HEADER = "header"
    QUERY = "query"
    BODY = "body"


class FieldConfidence(BaseModel):
    """Campo extraído com nível de confiança."""

    value: Any
    confidence: float = Field(..., ge=0.0, le=1.0)
    source: str = "extracted"  # "extracted", "user_input", "default"
    evidence: Optional[str] = None  # Trecho que justifica a extração

    def is_confident(self, threshold: float = 0.7) -> bool:
        """Verifica se o campo tem confiança suficiente."""
        return self.confidence >= threshold


class EndpointConfig(BaseModel):
    """Configuração de um endpoint."""

    path: str
    method: str  # GET, POST, PUT, PATCH, DELETE
    summary: Optional[str] = None
    description: Optional[str] = None

    # Configurações de sincronização
    pagination: Optional[Dict[str, Any]] = None
    incremental: Optional[Dict[str, Any]] = None

    # Response
    response_key: Optional[str] = None  # Ex: "data", "items"
    response_type: str = "array"  # "array" ou "object"

    # Schema
    pk: str = "id"
    schema_properties: Dict[str, Dict[str, Any]] = Field(default_factory=dict)

    # Metadata
    tags: List[str] = Field(default_factory=list)
    confidence: float = 0.8


class IntegrationState(BaseModel):
    """
    Estado completo da integração sendo criada.

    Centraliza todo o estado do pipeline para garantir
    consistência e facilitar debug.
    """

    # Identificadores
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: Optional[str] = None
    organization_id: Optional[str] = None

    # Estado do pipeline
    current_step: PipelineStep = PipelineStep.IDENTIFICATION
    started_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Etapa 1: Identificação
    display_name: Optional[FieldConfidence] = None
    description: Optional[FieldConfidence] = None
    logo_url: Optional[str] = None
    slug: Optional[str] = None

    # Etapa 2: Importação
    source_type: Optional[str] = None  # "file", "url", "manual"
    source_url: Optional[str] = None
    source_content: Optional[str] = None
    source_format: Optional[str] = None  # "swagger", "openapi", "html", "pdf"

    # Etapa 3: Extração
    base_url: Optional[FieldConfidence] = None
    auth_mode: Optional[FieldConfidence] = None
    auth_params: Optional[FieldConfidence] = None
    auth_in: Optional[FieldConfidence] = None
    categories: List[str] = Field(default_factory=list)
    request_limits: Optional[Dict[str, Any]] = None

    # Etapa 4: Clarificação
    fields_needing_clarification: List[str] = Field(default_factory=list)
    current_clarification_field: Optional[str] = None
    clarification_history: List[Dict[str, Any]] = Field(default_factory=list)

    # Etapa 5-6: Endpoints
    endpoints: List[EndpointConfig] = Field(default_factory=list)
    current_endpoint_index: int = 0

    # YAML sendo construído
    yaml_draft: Dict[str, Any] = Field(default_factory=dict)

    # Validação
    validation_errors: List[str] = Field(default_factory=list)
    validation_warnings: List[str] = Field(default_factory=list)

    # Metadata
    metadata: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        use_enum_values = True

    def update_timestamp(self):
        """Atualiza o timestamp de modificação."""
        self.updated_at = datetime.utcnow()

    def get_progress_percentage(self) -> float:
        """Retorna o progresso do pipeline em porcentagem."""
        steps = list(PipelineStep)
        current_index = steps.index(PipelineStep(self.current_step))
        return (current_index / (len(steps) - 1)) * 100

    def get_confident_fields(self, threshold: float = 0.7) -> Dict[str, Any]:
        """Retorna apenas campos com confiança suficiente."""
        confident = {}

        for field_name in ["display_name", "description", "base_url",
                          "auth_mode", "auth_params", "auth_in"]:
            field = getattr(self, field_name)
            if field and isinstance(field, FieldConfidence):
                if field.is_confident(threshold):
                    confident[field_name] = field.value

        return confident

    def get_fields_needing_input(self, threshold: float = 0.7) -> List[str]:
        """Retorna lista de campos que precisam de input do usuário."""
        needs_input = []

        required_fields = ["display_name", "base_url", "auth_mode"]

        for field_name in required_fields:
            field = getattr(self, field_name)
            if field is None:
                needs_input.append(field_name)
            elif isinstance(field, FieldConfidence) and not field.is_confident(threshold):
                needs_input.append(field_name)

        return needs_input

    def to_yaml_dict(self) -> Dict[str, Any]:
        """Converte o estado para formato YAML da plataforma."""

        # Extrair valores de FieldConfidence ou ExtractedField
        def get_value(field: Any) -> Any:
            if field is None:
                return None
            # Verifica se tem atributo 'value' (funciona para FieldConfidence e ExtractedField)
            if hasattr(field, 'value'):
                return field.value
            return field

        yaml_dict = {
            get_value(self.display_name) or "provider": {
                "display_name": get_value(self.display_name),
                "description": get_value(self.description),
                "slug": self.slug,
                "logo_url": self.logo_url,
                "categories": self.categories,
                "base_url": get_value(self.base_url),
                "auth_mode": get_value(self.auth_mode),
                "auth_params": get_value(self.auth_params) or {},
                "auth_in": get_value(self.auth_in) or "header",
                "request_limits": self.request_limits or {},
                "sync": {
                    "endpoints": [
                        {
                            "endpoint": ep.path,
                            "method": ep.method,
                            "summary": ep.summary,
                            "description": ep.description,
                            "pagination": ep.pagination,
                            "incremental": ep.incremental,
                            "response_key": ep.response_key,
                            "response_type": ep.response_type,
                            "pk": ep.pk,
                            "schema_properties": ep.schema_properties,
                            "tags": ep.tags,
                        }
                        for ep in self.endpoints
                    ]
                }
            }
        }

        return yaml_dict


class PipelineResponse(BaseModel):
    """Resposta padronizada do pipeline."""

    success: bool = True
    session_id: str
    step: PipelineStep
    yaml_update: Dict[str, Any] = Field(default_factory=dict)

    # Ações
    next_action: str = "continue"  # "continue", "ask_user", "done", "error"
    question: Optional[str] = None
    question_field: Optional[str] = None

    # Campos pendentes
    fields_pending: List[str] = Field(default_factory=list)

    # Preview de extração
    extraction_preview: Optional[Dict[str, Any]] = None

    # Erros
    errors: List[str] = Field(default_factory=list)
    message: Optional[str] = None

    # Progresso
    progress_percentage: float = 0.0
