"""
Session Manager - Gerenciamento de Sessões de Conversa

Sistema para gerenciar múltiplas sessões de conversa com contexto persistente.
"""
import logging
import uuid
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from threading import Lock

logger = logging.getLogger(__name__)


@dataclass
class SessionContext:
    """Contexto de uma sessão de conversa."""
    session_id: str
    user_id: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    last_activity: datetime = field(default_factory=datetime.now)
    conversation_history: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Contexto específico do OpenAPI Builder
    openapi_builder_state: Optional[Dict[str, Any]] = None
    
    # Configurações da sessão
    max_history_length: int = 50
    ttl_hours: int = 24
    
    def add_message(self, role: str, content: str, metadata: Optional[Dict[str, Any]] = None):
        """Adiciona uma mensagem ao histórico."""
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {}
        }
        
        self.conversation_history.append(message)
        self.last_activity = datetime.now()
        
        # Manter limite de histórico
        if len(self.conversation_history) > self.max_history_length:
            self.conversation_history = self.conversation_history[-self.max_history_length:]
    
    def get_recent_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Retorna histórico recente."""
        return self.conversation_history[-limit:] if self.conversation_history else []
    
    def is_expired(self) -> bool:
        """Verifica se a sessão expirou."""
        expiry_time = self.last_activity + timedelta(hours=self.ttl_hours)
        return datetime.now() > expiry_time
    
    def update_activity(self):
        """Atualiza timestamp da última atividade."""
        self.last_activity = datetime.now()
    
    def get_stats(self) -> Dict[str, Any]:
        """Retorna estatísticas da sessão."""
        return {
            "session_id": self.session_id,
            "user_id": self.user_id,
            "created_at": self.created_at.isoformat(),
            "last_activity": self.last_activity.isoformat(),
            "message_count": len(self.conversation_history),
            "is_expired": self.is_expired(),
            "has_openapi_builder": self.openapi_builder_state is not None,
            "metadata": self.metadata
        }


class SessionManager:
    """
    Gerenciador de sessões de conversa.
    
    Mantém múltiplas sessões ativas com contexto persistente,
    limpeza automática de sessões expiradas e thread-safety.
    """
    
    def __init__(self, cleanup_interval_minutes: int = 30):
        """
        Inicializa o gerenciador de sessões.
        
        Args:
            cleanup_interval_minutes: Intervalo para limpeza automática
        """
        self._sessions: Dict[str, SessionContext] = {}
        self._lock = Lock()
        self._cleanup_interval = cleanup_interval_minutes
        self._last_cleanup = datetime.now()
        
        logger.info("🗂️ SessionManager inicializado")
    
    def create_session(
        self,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> SessionContext:
        """
        Cria uma nova sessão.
        
        Args:
            user_id: ID do usuário (opcional)
            session_id: ID específico da sessão (opcional, gera automaticamente se não fornecido)
            metadata: Metadados adicionais
            
        Returns:
            Contexto da sessão criada
        """
        with self._lock:
            if session_id is None:
                session_id = str(uuid.uuid4())
            
            # Verificar se sessão já existe
            if session_id in self._sessions:
                logger.warning(f"⚠️ Sessão {session_id} já existe, sobrescrevendo")
            
            session = SessionContext(
                session_id=session_id,
                user_id=user_id,
                metadata=metadata or {}
            )
            
            self._sessions[session_id] = session
            
            logger.info(f"✨ Nova sessão criada: {session_id} (user: {user_id})")
            return session
    
    def get_session(self, session_id: str) -> Optional[SessionContext]:
        """
        Obtém uma sessão pelo ID.
        
        Args:
            session_id: ID da sessão
            
        Returns:
            Contexto da sessão ou None se não encontrada
        """
        with self._lock:
            session = self._sessions.get(session_id)
            
            if session:
                # Verificar se expirou
                if session.is_expired():
                    logger.info(f"🕐 Sessão expirada removida: {session_id}")
                    del self._sessions[session_id]
                    return None
                
                # Atualizar atividade
                session.update_activity()
                
            return session
    
    def get_or_create_session(
        self,
        session_id: str,
        user_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> SessionContext:
        """
        Obtém uma sessão existente ou cria uma nova.
        
        Args:
            session_id: ID da sessão
            user_id: ID do usuário
            metadata: Metadados adicionais
            
        Returns:
            Contexto da sessão
        """
        session = self.get_session(session_id)
        
        if session is None:
            session = self.create_session(
                user_id=user_id,
                session_id=session_id,
                metadata=metadata
            )
        
        return session
    
    def delete_session(self, session_id: str) -> bool:
        """
        Remove uma sessão.
        
        Args:
            session_id: ID da sessão
            
        Returns:
            True se removida, False se não encontrada
        """
        with self._lock:
            if session_id in self._sessions:
                del self._sessions[session_id]
                logger.info(f"🗑️ Sessão removida: {session_id}")
                return True
            return False
    
    def list_sessions(
        self,
        user_id: Optional[str] = None,
        include_expired: bool = False
    ) -> List[SessionContext]:
        """
        Lista sessões ativas.
        
        Args:
            user_id: Filtrar por usuário específico
            include_expired: Incluir sessões expiradas
            
        Returns:
            Lista de contextos de sessão
        """
        with self._lock:
            sessions = []
            
            for session in self._sessions.values():
                # Filtrar por usuário se especificado
                if user_id and session.user_id != user_id:
                    continue
                
                # Filtrar expiradas se não incluir
                if not include_expired and session.is_expired():
                    continue
                
                sessions.append(session)
            
            return sessions
    
    def cleanup_expired_sessions(self) -> int:
        """
        Remove sessões expiradas.
        
        Returns:
            Número de sessões removidas
        """
        with self._lock:
            expired_sessions = []
            
            for session_id, session in self._sessions.items():
                if session.is_expired():
                    expired_sessions.append(session_id)
            
            # Remover sessões expiradas
            for session_id in expired_sessions:
                del self._sessions[session_id]
            
            if expired_sessions:
                logger.info(f"🧹 {len(expired_sessions)} sessões expiradas removidas")
            
            self._last_cleanup = datetime.now()
            return len(expired_sessions)
    
    def auto_cleanup_if_needed(self):
        """Executa limpeza automática se necessário."""
        if datetime.now() - self._last_cleanup > timedelta(minutes=self._cleanup_interval):
            self.cleanup_expired_sessions()
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Retorna estatísticas do gerenciador.
        
        Returns:
            Estatísticas gerais
        """
        with self._lock:
            active_sessions = [s for s in self._sessions.values() if not s.is_expired()]
            expired_sessions = [s for s in self._sessions.values() if s.is_expired()]
            
            users = set(s.user_id for s in active_sessions if s.user_id)
            
            return {
                "total_sessions": len(self._sessions),
                "active_sessions": len(active_sessions),
                "expired_sessions": len(expired_sessions),
                "unique_users": len(users),
                "last_cleanup": self._last_cleanup.isoformat(),
                "cleanup_interval_minutes": self._cleanup_interval
            }
    
    def clear_all_sessions(self) -> int:
        """
        Remove todas as sessões.
        
        Returns:
            Número de sessões removidas
        """
        with self._lock:
            count = len(self._sessions)
            self._sessions.clear()
            logger.info(f"🧹 Todas as {count} sessões foram removidas")
            return count


# Instância global do gerenciador de sessões (singleton)
_session_manager: Optional[SessionManager] = None


def get_session_manager() -> SessionManager:
    """
    Retorna instância singleton do gerenciador de sessões.
    
    Returns:
        Instância do SessionManager
    """
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager()
    return _session_manager


def get_session_context(
    session_id: str,
    user_id: Optional[str] = None,
    create_if_not_exists: bool = True
) -> Optional[SessionContext]:
    """
    Função utilitária para obter contexto de sessão.
    
    Args:
        session_id: ID da sessão
        user_id: ID do usuário
        create_if_not_exists: Criar se não existir
        
    Returns:
        Contexto da sessão ou None
    """
    manager = get_session_manager()
    
    if create_if_not_exists:
        return manager.get_or_create_session(session_id, user_id)
    else:
        return manager.get_session(session_id)
