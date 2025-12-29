"""
Settings e Configurações da Aplicação

Gerencia todas as configurações via environment variables.
Padrão: Múltiplas classes separadas por contexto/domínio.
"""
import os
from functools import lru_cache
from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from app.configs.constants import LogLevelLiteral

DOTENV = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env")


class Settings(BaseSettings):
    """Configurações gerais da aplicação."""
    
    # API Info
    api_title: str = Field("Verssione AI Platform", title="API Title")
    api_version: str = Field("1.0.0", title="API Version")
    api_description: str = Field(
        "Plataforma de importação e transformação semântica de APIs",
        title="API Description"
    )
    
    # Server
    host: str = Field("0.0.0.0", title="Host")
    port: int = Field(8000, title="Port")
    log_level: LogLevelLiteral = Field("INFO", title="Log Level")
    
    model_config = SettingsConfigDict(env_file=DOTENV, extra="allow")


class LLMSettings(BaseSettings):
    """Configurações dos provedores de LLM."""
    
    # Provider Selection
    llm_provider: str = Field("litellm", title="LLM Provider")  # anthropic, openai, ou litellm
    
    # Anthropic (Claude)
    anthropic_api_key: Optional[str] = Field(None, title="Anthropic API Key")
    anthropic_model: str = Field("claude-3-5-sonnet-20241022", title="Anthropic Model")
    
    # OpenAI (GPT)
    openai_api_key: Optional[str] = Field(None, title="OpenAI API Key")
    openai_model: str = Field("gpt-4o-mini", title="OpenAI Model")
    
    # LiteLLM (Universal Provider com Fallbacks)
    litellm_primary_model: str = Field("gemini/gemini-2.0-flash-exp", title="LiteLLM Primary Model")
    litellm_api_base: Optional[str] = Field(None, title="LiteLLM Proxy Base URL")
    
    # Gemini Models
    gemini_api_key: Optional[str] = Field(None, title="Gemini API Key")
    gemini_model: str = Field("gemini-2.0-flash-exp", title="Gemini Model")
    
    # Gemini Pro Models
    geminipro_api_key: Optional[str] = Field(None, title="Gemini Pro API Key")
    geminipro_model: str = Field("gemini-1.5-pro", title="Gemini Pro Model")
    
    model_config = SettingsConfigDict(env_file=DOTENV, extra="allow")


class LLMGenerationSettings(BaseSettings):
    """Parâmetros de geração do LLM."""
    
    # Generation Parameters
    llm_temperature: float = Field(0.2, title="LLM Temperature", ge=0.0, le=2.0)
    llm_max_tokens: int = Field(4000, title="LLM Max Tokens", gt=0)
    llm_analysis_temperature: float = Field(
        0.3, 
        title="LLM Analysis Temperature",
        ge=0.0,
        le=2.0
    )
    
    # Parallel Processing Parameters
    llm_max_concurrent_requests: int = Field(
        10,
        title="LLM Max Concurrent Requests",
        description="Máximo de requisições LLM simultâneas (processamento paralelo)",
        ge=1,
        le=50
    )
    llm_enable_parallel_processing: bool = Field(
        True,
        title="Enable Parallel Processing",
        description="Habilita processamento paralelo de endpoints para APIs grandes"
    )
    
    model_config = SettingsConfigDict(env_file=DOTENV, extra="allow")


class HTTPSettings(BaseSettings):
    """Configurações do cliente HTTP."""
    
    # HTTP Client
    http_timeout: int = Field(30, title="HTTP Timeout (seconds)", gt=0)
    http_max_retries: int = Field(3, title="HTTP Max Retries", ge=0)
    
    model_config = SettingsConfigDict(env_file=DOTENV, extra="allow")


class AutoDiscoverySettings(BaseSettings):
    """Configurações de auto-descoberta de OpenAPI."""
    
    # Auto-discovery
    enable_auto_discovery: bool = Field(True, title="Enable Auto-discovery")
    max_discovery_attempts: int = Field(22, title="Max Discovery Attempts", gt=0)
    
    model_config = SettingsConfigDict(env_file=DOTENV, extra="allow")


class OutputSettings(BaseSettings):
    """Configurações de saída e armazenamento."""
    
    # YAML Output
    save_generated_yamls: bool = Field(False, title="Save Generated YAMLs")
    yaml_output_dir: str = Field("yaml/", title="YAML Output Directory")
    
    model_config = SettingsConfigDict(env_file=DOTENV, extra="allow")


class MCPSettings(BaseSettings):
    """Configurações do MCP (Model Context Protocol) Server."""
    
    # MCP Server
    enable_mcp_server: bool = Field(False, title="Enable MCP Server")
    mcp_server_name: str = Field("verssione-ai-openapi-importer", title="MCP Server Name")
    mcp_server_version: str = Field("1.0.0", title="MCP Server Version")
    
    # API interna (para MCP chamar)
    api_base_url: str = Field("http://localhost:8000", title="API Base URL")
    
    model_config = SettingsConfigDict(env_file=DOTENV, extra="allow")


class QdrantSettings(BaseSettings):
    """Configurações do Qdrant Vector Database."""

    # Connection
    qdrant_url: str = Field("http://localhost:6333", title="Qdrant URL")
    qdrant_api_key: Optional[str] = Field(None, title="Qdrant API Key")

    # Collection
    qdrant_collection_name: str = Field("openapi_specs", title="Qdrant Collection Name")
    qdrant_vector_size: int = Field(1536, title="Vector Size", gt=0)
    qdrant_distance_metric: str = Field("cosine", title="Distance Metric")

    model_config = SettingsConfigDict(env_file=DOTENV, extra="allow")


class KafkaSettings(BaseSettings):
    """Configurações do Apache Kafka."""

    # Connection
    kafka_bootstrap_servers: str = Field(
        "localhost:29092",
        title="Kafka Bootstrap Servers",
        description="Comma-separated list of Kafka broker addresses"
    )
    kafka_enabled: bool = Field(
        True,
        title="Kafka Enabled",
        description="Enable/disable Kafka integration for async processing"
    )

    # Topics
    kafka_topic_endpoints: str = Field(
        "openapi.endpoints.process",
        title="Endpoints Processing Topic",
        description="Topic for endpoint processing messages"
    )
    kafka_topic_results: str = Field(
        "openapi.endpoints.results",
        title="Endpoints Results Topic",
        description="Topic for processed endpoint results"
    )
    kafka_topic_transformations: str = Field(
        "openapi.transformations",
        title="Transformations Topic",
        description="Topic for complete transformation jobs"
    )

    # Consumer
    kafka_consumer_group: str = Field(
        "verssione-ai-workers",
        title="Consumer Group",
        description="Kafka consumer group ID"
    )
    kafka_auto_offset_reset: str = Field(
        "earliest",
        title="Auto Offset Reset",
        description="Where to start reading: earliest or latest"
    )

    # Producer
    kafka_producer_acks: str = Field(
        "all",
        title="Producer Acks",
        description="Acknowledgment level: 0, 1, or all"
    )
    kafka_producer_retries: int = Field(
        3,
        title="Producer Retries",
        description="Number of retries for failed sends"
    )

    # Worker
    worker_concurrency: int = Field(
        5,
        title="Worker Concurrency",
        description="Number of concurrent message processors per worker"
    )
    worker_batch_size: int = Field(
        10,
        title="Worker Batch Size",
        description="Maximum messages to process in a batch"
    )
    worker_batch_timeout_ms: int = Field(
        5000,
        title="Worker Batch Timeout",
        description="Maximum time to wait for batch to fill (ms)"
    )

    model_config = SettingsConfigDict(env_file=DOTENV, extra="allow")


# =============================================================================
# Factory Functions com Cache (Singleton Pattern)
# =============================================================================

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Retorna instância singleton de Settings."""
    return Settings()


@lru_cache(maxsize=1)
def get_llm_settings() -> LLMSettings:
    """Retorna instância singleton de LLMSettings."""
    return LLMSettings()


@lru_cache(maxsize=1)
def get_llm_generation_settings() -> LLMGenerationSettings:
    """Retorna instância singleton de LLMGenerationSettings."""
    return LLMGenerationSettings()


@lru_cache(maxsize=1)
def get_http_settings() -> HTTPSettings:
    """Retorna instância singleton de HTTPSettings."""
    return HTTPSettings()


@lru_cache(maxsize=1)
def get_auto_discovery_settings() -> AutoDiscoverySettings:
    """Retorna instância singleton de AutoDiscoverySettings."""
    return AutoDiscoverySettings()


@lru_cache(maxsize=1)
def get_output_settings() -> OutputSettings:
    """Retorna instância singleton de OutputSettings."""
    return OutputSettings()


@lru_cache(maxsize=1)
def get_mcp_settings() -> MCPSettings:
    """Retorna instância singleton de MCPSettings."""
    return MCPSettings()


@lru_cache(maxsize=1)
def get_qdrant_settings() -> QdrantSettings:
    """Retorna instância singleton de QdrantSettings."""
    return QdrantSettings()


@lru_cache(maxsize=1)
def get_kafka_settings() -> KafkaSettings:
    """Retorna instância singleton de KafkaSettings."""
    return KafkaSettings()


# =============================================================================
# Instâncias Globais (Singleton)
# =============================================================================

settings = get_settings()

llm_settings = get_llm_settings()

llm_generation_settings = get_llm_generation_settings()

http_settings = get_http_settings()

auto_discovery_settings = get_auto_discovery_settings()

output_settings = get_output_settings()

mcp_settings = get_mcp_settings()

qdrant_settings = get_qdrant_settings()

kafka_settings = get_kafka_settings()
