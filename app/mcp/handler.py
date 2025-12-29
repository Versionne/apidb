"""
MCP Handler

Processa requisições do MCP Server e chama os endpoints da API.
"""
import logging
from typing import Dict, Any, Optional
import httpx
import os
from jose import jwt
from datetime import datetime, timedelta

from app.mcp.schemas import ImportOpenAPIInput, ImportOpenAPIOutput
from app.configs.settings import mcp_settings
from app.commons.exceptions.base_exceptions import OpenAPIImportException

logger = logging.getLogger(__name__)


class MCPHandler:
    """
    Handler para processar requisições MCP.
    
    Converte requisições MCP em chamadas à API interna.
    """
    
    def __init__(self, api_base_url: str = None, user_id: Optional[str] = None, auth_token: Optional[str] = None):
        """
        Inicializa handler.
        
        Args:
            api_base_url: URL base da API (default: usa configuração)
            user_id: ID do usuário para gerar token interno (opcional)
            auth_token: Token JWT já validado para usar (opcional)
        """
        self.api_base_url = api_base_url or mcp_settings.api_base_url
        self.timeout = 1800  # 30 minutos para transformações LLM (APIs grandes como Omie com 441 endpoints)
        self.user_id = user_id
        self.auth_token = auth_token
    
    def _generate_internal_token(self, user_id: str) -> str:
        """
        Gera um token JWT interno para requisições MCP.
        
        Args:
            user_id: ID do usuário
            
        Returns:
            Token JWT válido
        """
        try:
            secret = os.getenv("NEXTAUTH_SECRET")
            if not secret:
                logger.warning("NEXTAUTH_SECRET não configurado, token interno não será gerado")
                return None
            
            payload = {
                "sub": user_id,
                "email": f"mcp-internal@verssione.ai",
                "name": "MCP Internal",
                "organizationId": user_id,
                "exp": datetime.utcnow() + timedelta(minutes=10)  # Token temporário de 10 minutos
            }
            
            token = jwt.encode(payload, secret, algorithm="HS256")
            logger.debug(f"✅ Token interno gerado para user_id: {user_id}")
            return token
        except Exception as e:
            logger.error(f"❌ Erro ao gerar token interno: {e}")
            return None
    
    async def import_openapi(self, input_data: ImportOpenAPIInput) -> ImportOpenAPIOutput:
        """
        Processa importação de OpenAPI.
        
        Args:
            input_data: Dados de entrada do MCP
            
        Returns:
            Resultado da importação
            
        Raises:
            OpenAPIImportException: Se falhar
        """
        logger.info(f"📥 MCP Request: mode={input_data.mode}")
        
        # Determinar endpoint baseado no mode
        endpoint_map = {
            "json": "/api/v1/openapi/import/json",
            "url": "/api/v1/openapi/import/url",
            "domain": "/api/v1/openapi/import/domain",
            "file": "/api/v1/openapi/import/file"
        }
        
        endpoint = endpoint_map.get(input_data.mode)
        if not endpoint:
            raise ValueError(f"Mode inválido: {input_data.mode}")
        
        # Preparar payload
        payload = self._prepare_payload(input_data)
        
        # Fazer requisição à API
        full_url = f"{self.api_base_url}{endpoint}"
        
        try:
            logger.debug(f"🔗 Calling API: {full_url}")
            
            # Preparar headers com autenticação
            headers = {"Content-Type": "application/json"}
            
            # Usar token fornecido ou gerar um novo se temos user_id
            token = self.auth_token
            if not token and self.user_id:
                token = self._generate_internal_token(self.user_id)
            
            if token:
                headers["Authorization"] = f"Bearer {token}"
                logger.debug("✅ Token de autenticação adicionado aos headers da requisição MCP")
            else:
                logger.warning("⚠️ Nenhum token de autenticação disponível para requisição MCP")
            
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                if input_data.mode == "file":
                    # File mode não é suportado via MCP (precisa de upload)
                    raise ValueError(
                        "Mode 'file' não é suportado via MCP. "
                        "Use 'json', 'url' ou 'domain'."
                    )
                
                response = await client.post(
                    full_url,
                    json=payload,
                    headers=headers
                )
                
                response.raise_for_status()
                result = response.json()
            
            # Verificar se é modo assíncrono ou síncrono
            is_async = result.get("async", False)
            
            if is_async:
                logger.info(f"🚀 MCP Async Job Started: {result.get('job_id')}")
                return ImportOpenAPIOutput(
                    success=result.get("success", True),
                    async_mode=True,
                    job_id=result.get("job_id"),
                    status=result.get("status", "processing"),
                    metadata=result.get("metadata", {}),
                    message=result.get("message", f"Transformação assíncrona iniciada via {input_data.mode}")
                )
            else:
                logger.info(f"✅ MCP Success: {result.get('integration_name')}")
                return ImportOpenAPIOutput(
                    success=result.get("success", True),
                    integration_name=result.get("integration_name"),
                    yaml_content=result.get("yaml_content"),
                    metadata=result.get("metadata", {}),
                    message=f"OpenAPI importado via {input_data.mode}"
                )
            
        except httpx.HTTPError as e:
            logger.error(f"❌ API Error: {str(e)}")
            raise OpenAPIImportException(
                f"Erro ao chamar API ({input_data.mode}): {str(e)}"
            )
        except Exception as e:
            logger.exception(f"❌ Unexpected Error: {str(e)}")
            raise OpenAPIImportException(
                f"Erro inesperado: {str(e)}"
            )
    
    def _prepare_payload(self, input_data: ImportOpenAPIInput) -> Dict[str, Any]:
        """
        Prepara payload para API.
        
        Args:
            input_data: Dados de entrada do MCP
            
        Returns:
            Payload formatado para a API
        """
        # Para mode='json', o payload deve ser o próprio OpenAPI spec (flatten)
        if input_data.mode == "json" and "openapi_spec" in input_data.query:
            # Extrair o OpenAPI spec diretamente
            payload = input_data.query["openapi_spec"].copy()
        else:
            # Para outros modes (url, domain), usar query diretamente
            payload = input_data.query.copy()
        
        # Adicionar campos opcionais se fornecidos
        if input_data.integration_name:
            payload["integration_name"] = input_data.integration_name
        
        if input_data.display_name:
            payload["display_name"] = input_data.display_name
        
        if input_data.categories:
            payload["categories"] = input_data.categories
        
        # Adicionar user_id para tracking no Qdrant
        if input_data.user_id:
            payload["user_id"] = input_data.user_id
        
        return payload

