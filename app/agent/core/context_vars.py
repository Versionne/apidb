"""
Context Variables para o Agente

Usa contextvars para compartilhar informações de contexto
entre diferentes partes do código de forma thread-safe.
"""
from contextvars import ContextVar
from typing import Optional

# Context var para armazenar o user_id da sessão atual
current_user_id: ContextVar[Optional[str]] = ContextVar('current_user_id', default=None)

# Context var para armazenar o session_id da conversa atual
current_session_id: ContextVar[Optional[str]] = ContextVar('current_session_id', default=None)

# Context var para armazenar o organization_id da sessão atual
current_organization_id: ContextVar[Optional[str]] = ContextVar('current_organization_id', default=None)


def set_current_user_id(user_id: Optional[str]) -> None:
    """
    Define o user_id para a execução atual.
    
    Args:
        user_id: ID do usuário ou None
    """
    current_user_id.set(user_id)


def get_current_user_id() -> Optional[str]:
    """
    Obtém o user_id da execução atual.
    
    Returns:
        user_id ou None se não definido
    """
    return current_user_id.get()


def clear_current_user_id() -> None:
    """Limpa o user_id da execução atual."""
    current_user_id.set(None)


def set_current_session_id(session_id: Optional[str]) -> None:
    """
    Define o session_id para a execução atual.
    
    Args:
        session_id: ID da sessão de conversa ou None
    """
    current_session_id.set(session_id)


def get_current_session_id() -> Optional[str]:
    """
    Obtém o session_id da execução atual.
    
    Returns:
        session_id ou None se não definido
    """
    return current_session_id.get()


def clear_current_session_id() -> None:
    """Limpa o session_id da execução atual."""
    current_session_id.set(None)


def set_current_organization_id(organization_id: Optional[str]) -> None:
    """
    Define o organization_id para a execução atual.

    Args:
        organization_id: ID da organização ou None
    """
    current_organization_id.set(organization_id)


def get_current_organization_id() -> Optional[str]:
    """
    Obtém o organization_id da execução atual.

    Returns:
        organization_id ou None se não definido
    """
    return current_organization_id.get()


def clear_current_organization_id() -> None:
    """Limpa o organization_id da execução atual."""
    current_organization_id.set(None)

