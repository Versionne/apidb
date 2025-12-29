"""
Error Handler

Tratamento simplificado de erros do agente.
"""
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class ErrorHandler:
    """
    Handler simplificado para tratamento de erros.

    Converte exceções em mensagens amigáveis para o usuário.
    """

    def __init__(self):
        self.error_patterns = {
            "network": "Problema de conectividade. Verifique sua internet.",
            "timeout": "Operação demorou muito. Tente novamente.",
            "validation": "Dados inválidos fornecidos.",
            "authentication": "Erro de autenticação.",
            "permission": "Sem permissão para executar esta ação.",
            "tool": "Erro na execução da ferramenta.",
            "llm": "Erro no processamento de linguagem."
        }

    async def handle(self, error: Exception, context: Optional[Dict[str, Any]] = None) -> str:
        """
        Trata uma exceção e retorna mensagem amigável.

        Args:
            error: Exceção ocorrida
            context: Contexto adicional do erro

        Returns:
            Mensagem amigável para o usuário
        """
        error_type = type(error).__name__
        error_message = str(error)

        logger.exception(f"Erro tratado: {error_type} - {error_message}")

        # Categorizar erro
        category = self._categorize_error(error_message)

        # Gerar mensagem amigável
        user_message = self._get_user_message(category, error_message)

        # Log detalhado para debugging
        if context:
            logger.error(f"Contexto do erro: {context}")

        return user_message

    def _categorize_error(self, error_message: str) -> str:
        """
        Categoriza o erro baseado na mensagem.

        Args:
            error_message: Mensagem do erro

        Returns:
            Categoria do erro
        """
        error_lower = error_message.lower()

        for pattern, category in self.error_patterns.items():
            if pattern in error_lower:
                return category

        return "unknown"

    def _get_user_message(self, category: str, original_message: str) -> str:
        """
        Retorna mensagem amigável baseada na categoria.

        Args:
            category: Categoria do erro
            original_message: Mensagem original do erro

        Returns:
            Mensagem amigável
        """
        # Se encontrou categoria conhecida, usar mensagem padrão
        for pattern, message in self.error_patterns.items():
            if category == pattern:
                return f"❌ {message}"

        # Para erros desconhecidos
        return "❌ Ocorreu um erro inesperado. Nossa equipe foi notificada."

    def get_error_patterns(self) -> Dict[str, str]:
        """
        Retorna os padrões de erro configurados.

        Returns:
            Dicionário de padrões
        """
        return self.error_patterns.copy()
