"""
Configurações do Agente Conversacional

Configurações consolidadas e simplificadas para o agente.
"""
from typing import Optional
from pydantic import BaseModel, Field


class AgentConfig(BaseModel):
    """Configurações principais do agente."""

    # LLM
    temperature: float = Field(0.1, description="Temperatura do LLM")
    max_tokens: int = Field(2000, description="Máximo de tokens na resposta")
    model_name: Optional[str] = Field(None, description="Nome do modelo (opcional)")

    # Performance
    max_iterations: int = Field(50, description="Máximo de iterações do agente")
    max_execution_time: int = Field(600, description="Timeout de execução (segundos)")

    # Conversa
    max_history_length: int = Field(50, description="Máximo de mensagens no histórico")
    memory_enabled: bool = Field(True, description="Habilitar memória de conversa")

    # Logging
    verbose_logging: bool = Field(True, description="Log detalhado")
    enable_metrics: bool = Field(True, description="Habilitar métricas")


# Instância global das configurações
agent_config = AgentConfig()
