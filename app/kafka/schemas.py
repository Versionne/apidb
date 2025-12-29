"""
Kafka Message Schemas

Schemas Pydantic para mensagens Kafka utilizadas no processamento
assíncrono de transformações OpenAPI.
"""
from datetime import datetime
from enum import Enum
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
import uuid


class MessageStatus(str, Enum):
    """Status de uma mensagem/job."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"


class EndpointProcessingMessage(BaseModel):
    """
    Mensagem para processar um único endpoint.
    
    Enviada para o tópico de processamento de endpoints quando uma
    transformação é iniciada. Cada endpoint é processado individualmente.
    """
    # Identificadores
    message_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    job_id: str = Field(..., description="ID do job de transformação pai")
    
    # Dados do endpoint
    path: str = Field(..., description="Path do endpoint (ex: /users)")
    method: str = Field(..., description="Método HTTP (get, post, etc)")
    operation: Dict[str, Any] = Field(..., description="Spec da operação OpenAPI")
    
    # Contexto para transformação
    context_data: Dict[str, Any] = Field(
        default_factory=dict,
        description="Dados de contexto serializados da transformação"
    )
    
    # Metadados
    created_at: datetime = Field(default_factory=datetime.utcnow)
    retry_count: int = Field(default=0)
    max_retries: int = Field(default=3)
    priority: int = Field(default=5, description="1=alta, 10=baixa")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class EndpointResultMessage(BaseModel):
    """
    Mensagem com resultado do processamento de um endpoint.
    
    Enviada para o tópico de resultados após um endpoint ser processado.
    """
    # Identificadores
    message_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    original_message_id: str = Field(..., description="ID da mensagem original processada")
    job_id: str = Field(..., description="ID do job de transformação pai")
    
    # Dados do endpoint processado
    path: str = Field(..., description="Path do endpoint")
    method: str = Field(..., description="Método HTTP")
    
    # Resultado
    status: MessageStatus = Field(default=MessageStatus.COMPLETED)
    endpoint_sync_data: Optional[Dict[str, Any]] = Field(
        None,
        description="Dados do EndpointSync processado"
    )
    error_message: Optional[str] = Field(None, description="Mensagem de erro se falhou")
    
    # Métricas
    processing_time_ms: int = Field(default=0)
    processed_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class TransformationJobMessage(BaseModel):
    """
    Mensagem para um job completo de transformação.
    
    Representa uma transformação OpenAPI completa que será dividida
    em múltiplas mensagens de endpoint.
    """
    # Identificadores
    job_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    
    # Dados da spec OpenAPI
    openapi_spec: Dict[str, Any] = Field(..., description="Spec OpenAPI completa")
    
    # Configurações
    integration_name: Optional[str] = Field(None, description="Nome da integração")
    display_name: Optional[str] = Field(None, description="Nome de exibição")
    categories: List[str] = Field(default_factory=list)
    user_id: Optional[str] = Field(None, description="ID do usuário/organização")
    
    # Endpoints a processar (se vazio, processa todos)
    target_endpoints: List[str] = Field(
        default_factory=list,
        description="Paths específicos para processar"
    )
    
    # Controle
    total_endpoints: int = Field(default=0, description="Total de endpoints no job")
    status: MessageStatus = Field(default=MessageStatus.PENDING)
    
    # Metadados
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class TransformationResultMessage(BaseModel):
    """
    Mensagem com resultado completo de uma transformação.
    
    Agregação de todos os endpoints processados, pronta para
    gerar o YAML final e salvar no Qdrant.
    """
    # Identificadores
    job_id: str = Field(..., description="ID do job de transformação")
    
    # Status
    status: MessageStatus = Field(default=MessageStatus.COMPLETED)
    
    # Resultados agregados
    integration_name: str = Field(..., description="Nome da integração")
    display_name: str = Field(..., description="Nome de exibição")
    categories: List[str] = Field(default_factory=list)
    
    # Endpoints processados
    processed_endpoints: Dict[str, Dict[str, Any]] = Field(
        default_factory=dict,
        description="Mapa path -> method -> EndpointSync data"
    )
    
    # Configurações extraídas
    auth_config: Dict[str, Any] = Field(default_factory=dict)
    rate_limits: Dict[str, int] = Field(default_factory=dict)
    base_url: str = Field(default="")
    description: Optional[str] = Field(None)
    docs_url: Optional[str] = Field(None)
    components: Optional[Dict[str, Any]] = Field(None)
    
    # Métricas
    total_endpoints: int = Field(default=0)
    successful_endpoints: int = Field(default=0)
    failed_endpoints: int = Field(default=0)
    total_processing_time_ms: int = Field(default=0)
    
    # YAML gerado
    yaml_content: Optional[str] = Field(None, description="YAML final gerado")
    saved_to_qdrant: bool = Field(default=False)
    saved_to_file: Optional[str] = Field(None, description="Path do arquivo salvo")
    
    # Metadados
    user_id: Optional[str] = Field(None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = Field(None)
    error_message: Optional[str] = Field(None)
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class JobProgressMessage(BaseModel):
    """
    Mensagem de progresso de um job (para websocket/SSE).
    """
    job_id: str
    status: MessageStatus
    progress_percent: float = Field(ge=0, le=100)
    current_endpoint: Optional[str] = Field(None)
    processed_count: int = Field(default=0)
    total_count: int = Field(default=0)
    message: Optional[str] = Field(None)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

