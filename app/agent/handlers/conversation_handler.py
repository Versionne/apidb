"""
Conversation Handler

Gerencia validação, contexto e memória de conversas.
"""
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

from app.agent.config import agent_config

logger = logging.getLogger(__name__)


class ValidationResult:
    """Resultado da validação de entrada."""

    def __init__(self, valid: bool, error_message: Optional[str] = None):
        self.is_valid = valid
        self.error_message = error_message


class ConversationHandler:
    """
    Handler para gerenciamento de conversas com suporte a sessões.

    Responsabilidades:
    - Validar mensagens de entrada
    - Construir contexto de conversa por sessão
    - Manter histórico de mensagens por sessão
    - Integrar com SessionManager
    """

    def __init__(self):
        # Manter compatibilidade com versão anterior (sessão padrão)
        self.conversation_history: List[Dict[str, Any]] = []

    async def validate(self, message: str) -> ValidationResult:
        """
        Valida uma mensagem de entrada.

        Args:
            message: Mensagem do usuário

        Returns:
            Resultado da validação
        """
        if not message or not message.strip():
            return ValidationResult(valid=False, error_message="Mensagem vazia não é permitida")

        if len(message.strip()) > 10000:  # Limite de segurança
            return ValidationResult(valid=False, error_message="Mensagem muito longa")

        return ValidationResult(valid=True)

    async def build_context(
        self, 
        message: str, 
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Constrói o contexto para processamento da mensagem.

        Args:
            message: Mensagem do usuário
            session_id: ID da sessão (opcional)

        Returns:
            Contexto estruturado
        """
        from app.agent.core.session_manager import get_session_context
        
        context = {
            "message": message.strip(),
            "timestamp": datetime.now().isoformat(),
            "session_id": session_id
        }

        # Se há session_id, usar contexto da sessão
        if session_id and agent_config.memory_enabled:
            session_context = get_session_context(session_id)
            if session_context:
                context["history"] = session_context.get_recent_history()
                context["conversation_length"] = len(session_context.conversation_history)
                context["session_metadata"] = session_context.metadata
            else:
                context["conversation_length"] = 0
                context["history"] = []
        else:
            # Fallback para comportamento anterior (compatibilidade)
            context["conversation_length"] = len(self.conversation_history)
            if agent_config.memory_enabled:
                context["history"] = self._get_recent_history()

        return context

    async def update_memory(
        self, 
        user_message: str, 
        assistant_response: str,
        session_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Atualiza a memória da conversa.

        Args:
            user_message: Mensagem do usuário
            assistant_response: Resposta do assistente
            session_id: ID da sessão (opcional)
            metadata: Metadados adicionais (opcional)
        """
        if not agent_config.memory_enabled:
            return

        # Se há session_id, usar contexto da sessão
        if session_id:
            from app.agent.core.session_manager import get_session_context
            
            session_context = get_session_context(session_id)
            if session_context:
                # Adicionar mensagens à sessão
                session_context.add_message("user", user_message, metadata)
                session_context.add_message("assistant", assistant_response, metadata)
                
                logger.debug(f"Memória da sessão {session_id} atualizada: {len(session_context.conversation_history)} mensagens")
                return

        # Fallback para comportamento anterior (compatibilidade)
        self.conversation_history.append({
            "role": "user",
            "content": user_message,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {}
        })

        self.conversation_history.append({
            "role": "assistant",
            "content": assistant_response,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {}
        })

        # Manter limite de histórico
        if len(self.conversation_history) > agent_config.max_history_length:
            self.conversation_history = self.conversation_history[-agent_config.max_history_length:]

        logger.debug(f"Memória global atualizada: {len(self.conversation_history)} mensagens")

    async def clear_memory(self, session_id: Optional[str] = None):
        """
        Limpa a memória da conversa.
        
        Args:
            session_id: ID da sessão específica (opcional)
        """
        if session_id:
            from app.agent.core.session_manager import get_session_manager
            
            manager = get_session_manager()
            if manager.delete_session(session_id):
                logger.info(f"Memória da sessão {session_id} limpa")
            else:
                logger.warning(f"Sessão {session_id} não encontrada para limpeza")
        else:
            # Limpar memória global (compatibilidade)
            self.conversation_history.clear()
            logger.info("Memória global da conversa limpa")

    def _get_recent_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Retorna o histórico recente de mensagens.

        Args:
            limit: Número máximo de mensagens

        Returns:
            Lista das mensagens mais recentes
        """
        return self.conversation_history[-limit:] if self.conversation_history else []

    def get_stats(self) -> Dict[str, Any]:
        """
        Retorna estatísticas da conversa.

        Returns:
            Estatísticas básicas
        """
        return {
            "total_messages": len(self.conversation_history),
            "memory_enabled": agent_config.memory_enabled,
            "max_history_length": agent_config.max_history_length
        }
