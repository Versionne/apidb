"""
Logging Handler

Handler básico para logging das operações do agente.
"""
import logging
import time
from typing import Dict, Any, Optional
from datetime import datetime

from app.agent.config import agent_config

logger = logging.getLogger(__name__)


class LoggingHandler:
    """
    Handler simplificado para logging.

    Registra operações importantes e métricas básicas.
    """

    def __init__(self):
        self.operation_counts: Dict[str, int] = {}
        self.performance_metrics: Dict[str, list] = {}

    async def log_operation(
        self,
        operation: str,
        details: Optional[Dict[str, Any]] = None,
        level: str = "info"
    ):
        """
        Registra uma operação no log.

        Args:
            operation: Nome da operação
            details: Detalhes adicionais
            level: Nível de log (debug, info, warning, error)
        """
        if not agent_config.verbose_logging and level == "debug":
            return

        # Contar operações
        self.operation_counts[operation] = self.operation_counts.get(operation, 0) + 1

        # Preparar mensagem
        message = f"[{operation.upper()}]"
        if details:
            message += f" {details}"

        # Log baseado no nível
        log_method = getattr(logger, level, logger.info)
        log_method(message)

    async def log_performance(
        self,
        operation: str,
        start_time: float,
        details: Optional[Dict[str, Any]] = None
    ):
        """
        Registra métricas de performance.

        Args:
            operation: Nome da operação
            start_time: Tempo inicial (time.time())
            details: Detalhes adicionais
        """
        duration = time.time() - start_time

        # Armazenar métrica
        if operation not in self.performance_metrics:
            self.performance_metrics[operation] = []
        self.performance_metrics[operation].append(duration)

        # Log com performance
        log_details = {"duration": ".2f", "operation": operation}
        if details:
            log_details.update(details)

        await self.log_operation(
            f"{operation}_completed",
            log_details,
            "info" if duration < 5.0 else "warning"
        )

    def get_stats(self) -> Dict[str, Any]:
        """
        Retorna estatísticas de logging.

        Returns:
            Estatísticas consolidadas
        """
        stats = {
            "total_operations": sum(self.operation_counts.values()),
            "operation_counts": self.operation_counts.copy(),
            "performance_summary": {}
        }

        # Calcular médias de performance
        for operation, times in self.performance_metrics.items():
            if times:
                stats["performance_summary"][operation] = {
                    "count": len(times),
                    "avg_duration": sum(times) / len(times),
                    "max_duration": max(times),
                    "min_duration": min(times)
                }

        return stats

    def reset_stats(self):
        """Reseta todas as estatísticas."""
        self.operation_counts.clear()
        self.performance_metrics.clear()
        logger.info("Estatísticas de logging resetadas")
