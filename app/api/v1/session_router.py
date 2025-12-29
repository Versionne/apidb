"""
Session Router - Endpoints para Gerenciamento de Sessões

Endpoints específicos para gerenciar sessões de conversa.
"""
import logging
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel, Field

from app.agent.core.session_manager import get_session_manager, SessionContext
from app.commons.auth import verify_token, TokenData

logger = logging.getLogger(__name__)

# Criar router
session_router = APIRouter(prefix="/sessions", tags=["Sessions"])


class CreateSessionRequest(BaseModel):
    """Modelo de requisição para criar sessão."""
    user_id: Optional[str] = Field(None, description="ID do usuário")
    session_id: Optional[str] = Field(None, description="ID específico da sessão (opcional)")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Metadados adicionais")


class SessionResponse(BaseModel):
    """Modelo de resposta de sessão."""
    session_id: str = Field(..., description="ID da sessão")
    user_id: Optional[str] = Field(None, description="ID do usuário")
    created_at: str = Field(..., description="Data de criação")
    last_activity: str = Field(..., description="Última atividade")
    message_count: int = Field(..., description="Número de mensagens")
    is_expired: bool = Field(..., description="Se a sessão expirou")
    has_openapi_builder: bool = Field(..., description="Se tem OpenAPI builder ativo")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Metadados da sessão")


class SessionStatsResponse(BaseModel):
    """Modelo de resposta de estatísticas de sessões."""
    total_sessions: int = Field(..., description="Total de sessões")
    active_sessions: int = Field(..., description="Sessões ativas")
    expired_sessions: int = Field(..., description="Sessões expiradas")
    unique_users: int = Field(..., description="Usuários únicos")
    last_cleanup: str = Field(..., description="Última limpeza")
    cleanup_interval_minutes: int = Field(..., description="Intervalo de limpeza em minutos")


@session_router.post("/create", response_model=SessionResponse)
async def create_session(
    request: CreateSessionRequest,
    current_user: TokenData = Depends(verify_token)
) -> SessionResponse:
    """
    Cria uma nova sessão de conversa.
    
    Se session_id não for fornecido, será gerado automaticamente.
    
    Requer autenticação via Bearer token.
    """
    try:
        manager = get_session_manager()
        
        session = manager.create_session(
            user_id=request.user_id,
            session_id=request.session_id,
            metadata=request.metadata
        )
        
        stats = session.get_stats()
        
        logger.info(f"✨ Nova sessão criada via API: {session.session_id}")
        
        return SessionResponse(
            session_id=stats["session_id"],
            user_id=stats["user_id"],
            created_at=stats["created_at"],
            last_activity=stats["last_activity"],
            message_count=stats["message_count"],
            is_expired=stats["is_expired"],
            has_openapi_builder=stats["has_openapi_builder"],
            metadata=stats["metadata"]
        )
        
    except Exception as e:
        logger.exception(f"❌ Erro ao criar sessão: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao criar sessão: {str(e)}"
        )


@session_router.get("/{session_id}", response_model=SessionResponse)
async def get_session(
    session_id: str,
    current_user: TokenData = Depends(verify_token)
) -> SessionResponse:
    """
    Obtém informações de uma sessão específica.
    
    Requer autenticação via Bearer token.
    """
    try:
        manager = get_session_manager()
        session = manager.get_session(session_id)
        
        if not session:
            raise HTTPException(
                status_code=404,
                detail=f"Sessão {session_id} não encontrada ou expirada"
            )
        
        stats = session.get_stats()
        
        return SessionResponse(
            session_id=stats["session_id"],
            user_id=stats["user_id"],
            created_at=stats["created_at"],
            last_activity=stats["last_activity"],
            message_count=stats["message_count"],
            is_expired=stats["is_expired"],
            has_openapi_builder=stats["has_openapi_builder"],
            metadata=stats["metadata"]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"❌ Erro ao obter sessão: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao obter sessão: {str(e)}"
        )


@session_router.delete("/{session_id}")
async def delete_session(
    session_id: str,
    current_user: TokenData = Depends(verify_token)
):
    """
    Remove uma sessão específica.
    
    Requer autenticação via Bearer token.
    """
    try:
        manager = get_session_manager()
        success = manager.delete_session(session_id)
        
        if not success:
            raise HTTPException(
                status_code=404,
                detail=f"Sessão {session_id} não encontrada"
            )
        
        logger.info(f"🗑️ Sessão removida via API: {session_id}")
        
        return {
            "success": True,
            "message": f"Sessão {session_id} removida com sucesso",
            "session_id": session_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"❌ Erro ao remover sessão: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao remover sessão: {str(e)}"
        )


@session_router.get("/", response_model=List[SessionResponse])
async def list_sessions(
    user_id: Optional[str] = Query(None, description="Filtrar por usuário específico"),
    include_expired: bool = Query(False, description="Incluir sessões expiradas"),
    current_user: TokenData = Depends(verify_token)
) -> List[SessionResponse]:
    """
    Lista todas as sessões ativas.
    
    Pode filtrar por usuário específico e incluir sessões expiradas.
    
    Requer autenticação via Bearer token.
    """
    try:
        manager = get_session_manager()
        sessions = manager.list_sessions(user_id=user_id, include_expired=include_expired)
        
        response_sessions = []
        for session in sessions:
            stats = session.get_stats()
            response_sessions.append(SessionResponse(
                session_id=stats["session_id"],
                user_id=stats["user_id"],
                created_at=stats["created_at"],
                last_activity=stats["last_activity"],
                message_count=stats["message_count"],
                is_expired=stats["is_expired"],
                has_openapi_builder=stats["has_openapi_builder"],
                metadata=stats["metadata"]
            ))
        
        logger.info(f"📋 Listando {len(response_sessions)} sessões via API")
        
        return response_sessions
        
    except Exception as e:
        logger.exception(f"❌ Erro ao listar sessões: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao listar sessões: {str(e)}"
        )


@session_router.get("/user/{user_id}", response_model=List[SessionResponse])
async def get_user_sessions(
    user_id: str,
    include_expired: bool = Query(False, description="Incluir sessões expiradas"),
    current_user: TokenData = Depends(verify_token)
) -> List[SessionResponse]:
    """
    Lista todas as sessões de um usuário específico.
    
    Requer autenticação via Bearer token.
    """
    return await list_sessions(user_id=user_id, include_expired=include_expired)


@session_router.post("/cleanup")
async def cleanup_expired_sessions(
    current_user: TokenData = Depends(verify_token)
):
    """
    Remove manualmente todas as sessões expiradas.
    
    Requer autenticação via Bearer token.
    """
    try:
        manager = get_session_manager()
        removed_count = manager.cleanup_expired_sessions()
        
        logger.info(f"🧹 Limpeza manual executada via API: {removed_count} sessões removidas")
        
        return {
            "success": True,
            "message": f"{removed_count} sessões expiradas foram removidas",
            "removed_count": removed_count
        }
        
    except Exception as e:
        logger.exception(f"❌ Erro na limpeza de sessões: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Erro na limpeza de sessões: {str(e)}"
        )


@session_router.get("/stats/overview", response_model=SessionStatsResponse)
async def get_session_stats(
    current_user: TokenData = Depends(verify_token)
) -> SessionStatsResponse:
    """
    Obtém estatísticas gerais das sessões.
    
    Requer autenticação via Bearer token.
    """
    try:
        manager = get_session_manager()
        stats = manager.get_stats()
        
        return SessionStatsResponse(
            total_sessions=stats["total_sessions"],
            active_sessions=stats["active_sessions"],
            expired_sessions=stats["expired_sessions"],
            unique_users=stats["unique_users"],
            last_cleanup=stats["last_cleanup"],
            cleanup_interval_minutes=stats["cleanup_interval_minutes"]
        )
        
    except Exception as e:
        logger.exception(f"❌ Erro ao obter estatísticas: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao obter estatísticas: {str(e)}"
        )


@session_router.delete("/all")
async def clear_all_sessions(
    current_user: TokenData = Depends(verify_token)
):
    """
    Remove todas as sessões (usar com cuidado).
    
    Requer autenticação via Bearer token.
    """
    try:
        manager = get_session_manager()
        removed_count = manager.clear_all_sessions()
        
        logger.warning(f"⚠️ Todas as sessões foram removidas via API: {removed_count} sessões")
        
        return {
            "success": True,
            "message": f"Todas as {removed_count} sessões foram removidas",
            "removed_count": removed_count
        }
        
    except Exception as e:
        logger.exception(f"❌ Erro ao limpar todas as sessões: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao limpar todas as sessões: {str(e)}"
        )


@session_router.get("/{session_id}/history")
async def get_session_history(
    session_id: str,
    limit: int = Query(50, description="Número máximo de mensagens", ge=1, le=100),
    current_user: TokenData = Depends(verify_token)
):
    """
    Obtém o histórico de conversa de uma sessão.
    
    Requer autenticação via Bearer token.
    """
    try:
        manager = get_session_manager()
        session = manager.get_session(session_id)
        
        if not session:
            raise HTTPException(
                status_code=404,
                detail=f"Sessão {session_id} não encontrada ou expirada"
            )
        
        history = session.get_recent_history(limit)
        
        return {
            "session_id": session_id,
            "history": history,
            "total_messages": len(session.conversation_history),
            "returned_messages": len(history)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"❌ Erro ao obter histórico: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao obter histórico: {str(e)}"
        )
