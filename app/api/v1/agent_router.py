"""
Agent Router

Endpoints simplificados para interação com o agente conversacional.
"""
import logging
import yaml
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from app.agent.core import Agent, GraphPipeline
from app.agent.handlers import ConversationHandler, MCPHandler, ErrorHandler, LoggingHandler
from app.agent.tools.mcp_tools import get_tool_names
from app.commons.auth import verify_token, TokenData
logger = logging.getLogger(__name__)

# Criar router
agent_router = APIRouter(prefix="/agent", tags=["Agent"])

# Instância global da pipeline (singleton)
_pipeline_instance: Optional[GraphPipeline] = None


def get_pipeline() -> GraphPipeline:
    """Factory function para obter instância da pipeline LangGraph."""
    global _pipeline_instance
    if _pipeline_instance is None:
        try:
            # Criar pipeline LangGraph
            pipeline = GraphPipeline()

            _pipeline_instance = pipeline
            logger.info("🤖 Pipeline LangGraph do agente inicializada")

        except Exception as e:
            logger.exception(f"❌ Erro ao inicializar pipeline LangGraph: {str(e)}")
            raise HTTPException(
                status_code=500,
                detail="Erro ao inicializar pipeline do agente"
            )
    return _pipeline_instance


class ChatRequest(BaseModel):
    """Modelo de requisição para chat."""
    message: str = Field(..., description="Mensagem do usuário", min_length=1, max_length=100000)
    session_id: Optional[str] = Field(None, description="ID da sessão (opcional, será gerado se não fornecido)")
    user_id: Optional[str] = Field(None, description="ID do usuário NextAuth (obrigatório para tracking)")
    openapi_json: Optional[Dict[str, Any]] = Field(None, description="Especificação OpenAPI JSON (opcional, para upload de arquivo)")


class ChatResponse(BaseModel):
    """Modelo de resposta do chat."""
    response: str = Field(..., description="Resposta do agente")
    success: bool = Field(..., description="Se a execução foi bem-sucedida")
    error: Optional[str] = Field(None, description="Mensagem de erro (se aplicável)")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Metadados da resposta")
    session_id: str = Field(..., description="ID da sessão utilizada")
    open_api: Optional[Dict[str, Any]] = Field(None, description="Especificação OpenAPI atual (se aplicável)")


@agent_router.post("/chat", response_model=ChatResponse)
async def chat_with_agent(
    request: ChatRequest,
    current_user: TokenData = Depends(verify_token)
) -> ChatResponse:
    """
    Conversa com o agente.

    Envie uma mensagem e receba uma resposta do agente que pode usar
    ferramentas MCP para processar APIs OpenAPI.
    
    Suporte a sessões múltiplas: cada sessão mantém seu próprio contexto
    e histórico de conversa independente.
    
    Requer autenticação via Bearer token.
    """
    try:
        from app.agent.core.session_manager import get_session_context
        import uuid
        
        pipeline = get_pipeline()

        # Obter ou gerar session_id
        session_id = request.session_id or str(uuid.uuid4())
        
        # Usar user_id do token se não fornecido na requisição
        user_id = request.user_id or current_user.sub
        
        # Garantir que a sessão existe
        session_context = get_session_context(
            session_id=session_id,
            user_id=user_id,
            create_if_not_exists=True
        )

        logger.info(f"💬 Processando mensagem: {len(request.message)} caracteres (sessão: {session_id}, user_id: {user_id})")

        # Definir user_id, session_id e organization_id no contexto para ser usado pelas ferramentas
        from app.agent.core.context_vars import (
            set_current_user_id, clear_current_user_id,
            set_current_session_id, clear_current_session_id,
            set_current_organization_id, clear_current_organization_id
        )
        set_current_user_id(user_id)
        set_current_session_id(session_id)
        # Definir organization_id do token JWT no contexto
        organization_id = getattr(current_user, 'organizationId', None) or getattr(current_user, 'organization_id', None)
        set_current_organization_id(organization_id)
        
        try:
            # Se houver JSON OpenAPI anexado, processar diretamente
            if request.openapi_json:
                logger.info(f"📎 JSON OpenAPI anexado (chaves: {list(request.openapi_json.keys())})")
            
                # Importar MCPHandler para chamar a ferramenta diretamente
                from app.agent.handlers import MCPHandler
                
                # Passar user_id para que o MCP Handler possa gerar token interno
                mcp_handler = MCPHandler(user_id=user_id)
            
                try:
                    # Chamar import_openapi_direct (novo método público)
                    # Adicionar user_id aos metadados se fornecido
                    query_data = {"openapi_spec": request.openapi_json}
                    
                    result_dict = await mcp_handler.import_openapi_direct(
                        mode="json",
                        query=query_data,
                        user_id=user_id  # Passa user_id para tracking
                    )
                    
                    # Formatar resposta amigável
                    if result_dict.get("success"):
                        # Verificar se é modo assíncrono
                        is_async = result_dict.get("async", False)
                        
                        if is_async:
                            # Modo assíncrono - retornar informações do job
                            job_id = result_dict.get("job_id", "")
                            status = result_dict.get("status", "processing")
                            metadata = result_dict.get("metadata", {})
                            message = result_dict.get("message", "Processamento iniciado")
                            
                            response_text = f"""🚀 **Processamento Assíncrono Iniciado!**

📋 **Job ID:** `{job_id}`

⏳ **Status:** {status}

📊 **Detalhes:**
- Endpoints a processar: {metadata.get('endpoints_count', 'N/A')}
- Modo: {metadata.get('processing_mode', 'kafka_async')}

💡 {message}

⚠️ O processamento está sendo realizado em background. 
O YAML será salvo automaticamente quando concluído.
"""
                            return ChatResponse(
                                response=response_text,
                                success=True,
                                error=None,
                                metadata={"async": True, "job_id": job_id, "status": status, **metadata},
                                session_id=session_id,
                                open_api=request.openapi_json
                            )
                        
                        # Modo síncrono - processar normalmente
                        yaml_content = result_dict.get("yaml_content", "")
                        integration_name = result_dict.get("integration_name", "unknown")
                        metadata = result_dict.get("metadata", {})
                        
                        # Extrair informações do YAML para garantir dados corretos
                        auth_mode = "Nenhuma"
                        pagination_detected = "Nenhuma"
                        
                        try:
                            # Parsear YAML para extrair informações reais
                            yaml_data = yaml.safe_load(yaml_content)
                            if yaml_data and integration_name in yaml_data:
                                integration_data = yaml_data[integration_name]
                                
                                # Extrair auth_mode do YAML
                                auth_mode_raw = integration_data.get('auth_mode', metadata.get('auth_mode', 'NONE'))
                                # Normalizar para formato legível
                                auth_mode_map = {
                                    'OAUTH2': 'OAuth2',
                                    'API_KEY': 'API Key',
                                    'BEARER': 'Bearer Token',
                                    'BASIC': 'Basic Auth',
                                    'NONE': 'Nenhuma',
                                    'none': 'Nenhuma',
                                    None: 'Nenhuma'
                                }
                                auth_mode = auth_mode_map.get(auth_mode_raw, auth_mode_raw or 'Nenhuma')
                                
                                # Detectar paginação nos syncs
                                syncs = integration_data.get('syncs', {})
                                has_pagination = False
                                for sync_path, sync_config in syncs.items():
                                    # Verificar se algum endpoint tem paginação habilitada
                                    for method in ['get', 'post', 'put', 'patch', 'delete']:
                                        method_config = sync_config.get(method, {})
                                        if method_config.get('pagination', {}).get('enabled'):
                                            has_pagination = True
                                            break
                                    if has_pagination:
                                        break
                                
                                pagination_detected = "Detectada" if has_pagination else "Nenhuma"
                        except Exception as e:
                            logger.warning(f"⚠️ Erro ao parsear YAML para extrair metadados: {e}")
                            # Fallback para metadata se disponível
                            auth_mode_raw = metadata.get('auth_mode', 'NONE')
                            auth_mode_map = {
                                'OAUTH2': 'OAuth2',
                                'API_KEY': 'API Key',
                                'BEARER': 'Bearer Token',
                                'BASIC': 'Basic Auth',
                                'NONE': 'Nenhuma',
                                'none': 'Nenhuma',
                                None: 'Nenhuma'
                            }
                            auth_mode = auth_mode_map.get(auth_mode_raw, auth_mode_raw or 'Nenhuma')
                        
                        endpoints_count = metadata.get('endpoints_count', 0)
                        
                        response_text = f"""✅ **Especificação OpenAPI processada com sucesso!**

🎯 **Integração:** {integration_name}

📊 **Análise Detectada:**
{yaml_content[:500]}...

💡 **Detalhes da Transformação:**
- Autenticação: {auth_mode}
- Paginação: {pagination_detected}
- Endpoints: {endpoints_count}

📝 O YAML completo foi gerado e está pronto para uso na integração!
"""
                        
                        # Retornar resultado direto
                        return ChatResponse(
                            response=response_text,
                            success=True,
                            error=None,
                            metadata=metadata,
                            session_id=session_id,
                            open_api=request.openapi_json
                        )
                    else:
                        error_msg = result_dict.get("error", "Erro desconhecido ao processar OpenAPI")
                        return ChatResponse(
                            response=f"❌ Erro ao processar OpenAPI: {error_msg}",
                            success=False,
                            error=error_msg,
                            metadata={},
                            session_id=session_id,
                            open_api=None
                        )
                        
                except Exception as e:
                    logger.exception(f"❌ Erro ao processar JSON OpenAPI: {str(e)}")
                    return ChatResponse(
                        response=f"❌ Erro ao processar arquivo JSON: {str(e)}",
                        success=False,
                        error=str(e),
                        metadata={},
                        session_id=session_id,
                        open_api=None
                    )
            
            # Fluxo normal: sem JSON anexado
            # Executar pipeline com session_id
            result = await pipeline.execute(
                message=request.message,
                session_id=session_id
            )

            # Adicionar informações da sessão aos metadados
            session_metadata = {
                "session_stats": session_context.get_stats(),
                "conversation_length": len(session_context.conversation_history)
            }
            result.metadata.update(session_metadata)

            # Extrair JSON OpenAPI se disponível (para respostas estruturadas)
            open_api_spec = None
            if hasattr(result, 'structured_data') and result.structured_data:
                # Se a resposta foi estruturada, extrair o JSON OpenAPI
                open_api_spec = result.structured_data.get("open_api")

            # Preparar resposta
            return ChatResponse(
                response=result.response,
                success=result.success,
                error=result.error,
                metadata=result.metadata,
                session_id=session_id,
                open_api=open_api_spec
            )
        
        finally:
            # Sempre limpar o contexto ao finalizar
            clear_current_user_id()
            clear_current_session_id()
            clear_current_organization_id()

    except Exception as e:
        logger.exception(f"❌ Erro no chat: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Erro interno do agente: {str(e)}"
        )


class ClearMemoryRequest(BaseModel):
    """Modelo de requisição para limpeza de memória."""
    session_id: Optional[str] = Field(None, description="ID da sessão específica (opcional, limpa todas se não fornecido)")


@agent_router.post("/memory/clear")
async def clear_agent_memory(
    request: ClearMemoryRequest = None,
    current_user: TokenData = Depends(verify_token)
):
    """
    Limpa a memória do agente.

    Remove o histórico de conversa de uma sessão específica ou de todas as sessões.
    
    Requer autenticação via Bearer token.
    """
    try:
        pipeline = get_pipeline()
        session_id = request.session_id if request else None
        
        await pipeline.clear_memory(session_id)

        if session_id:
            logger.info(f"🧹 Memória da sessão {session_id} limpa via API")
            message = f"Memória da sessão {session_id} foi limpa com sucesso"
        else:
            logger.info("🧹 Memória global do agente limpa via API")
            message = "Memória global do agente foi limpa com sucesso"

        return {
            "success": True,
            "message": message,
            "session_id": session_id
        }

    except Exception as e:
        logger.exception(f"❌ Erro ao limpar memória: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao limpar memória: {str(e)}"
        )


@agent_router.get("/stats")
async def get_agent_stats(
    current_user: TokenData = Depends(verify_token)
):
    """
    Obtém estatísticas do agente.

    Retorna métricas de uso, performance e configurações atuais.
    
    Requer autenticação via Bearer token.
    """
    try:
        pipeline = get_pipeline()
        stats = pipeline.get_stats()

        return {
            "stats": stats,
            "status": "healthy"
        }

    except Exception as e:
        logger.exception(f"❌ Erro ao obter estatísticas: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao obter estatísticas: {str(e)}"
        )


@agent_router.get("/health")
async def agent_health_check():
    """
    Health check do agente.

    Verifica se o agente está funcionando corretamente.
    """
    try:
        pipeline = get_pipeline()

        return {
            "status": "healthy",
            "message": "Agente operacional",
            "timestamp": "2024-01-01T00:00:00Z"  # TODO: implementar timestamp real
        }

    except Exception as e:
        logger.exception(f"❌ Agente não saudável: {str(e)}")
        raise HTTPException(
            status_code=503,
            detail=f"Agente não está saudável: {str(e)}"
        )


@agent_router.get("/tools")
async def list_available_tools(
    current_user: TokenData = Depends(verify_token)
):
    """
    Lista ferramentas disponíveis.

    Retorna todas as ferramentas MCP que o agente pode usar.
    
    Requer autenticação via Bearer token.
    """
    try:

        tools_info = []
        for tool_name in get_tool_names():
            if tool_name == "import_openapi":
                tools_info.append({
                    "name": tool_name,
                    "description": "Importa e transforma especificação OpenAPI em YAML customizado usando IA",
                    "modes": ["json", "url", "domain"],
                    "features": [
                        "Detecção de autenticação",
                        "Identificação de paginação",
                        "Detecção de sincronização incremental",
                        "Extração de chaves primárias",
                        "Geração de YAML customizado"
                    ]
                })

        return {
            "tools": tools_info,
            "total": len(tools_info)
        }

    except Exception as e:
        logger.exception(f"❌ Erro ao listar ferramentas: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao listar ferramentas: {str(e)}"
        )
