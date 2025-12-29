"""
MCP Handler

Handler específico para execução de ferramentas MCP.
"""
import logging
from typing import Dict, Any, Optional
from datetime import datetime

from app.mcp.handler import MCPHandler as BaseMCPHandler
from app.agent.config import agent_config

logger = logging.getLogger(__name__)


class MCPHandler:
    """
    Handler simplificado para operações MCP.

    Centraliza todas as chamadas para ferramentas MCP,
    isolando a lógica de integração.
    """

    def __init__(self, user_id: Optional[str] = None, auth_token: Optional[str] = None):
        """
        Inicializa o handler MCP.
        
        Args:
            user_id: ID do usuário para gerar token interno
            auth_token: Token JWT já validado para usar
        """
        self.mcp_handler = BaseMCPHandler(user_id=user_id, auth_token=auth_token)
        self.last_execution_time: Optional[datetime] = None
        self.execution_count = 0
        self.user_id = user_id

    async def execute_tool(self, tool_name: str, tool_args: Dict[str, Any]) -> str:
        """
        Executa uma ferramenta MCP específica.

        Args:
            tool_name: Nome da ferramenta
            tool_args: Argumentos da ferramenta

        Returns:
            Resultado da execução formatado como string

        Raises:
            ValueError: Se a ferramenta não for suportada
        """
        start_time = datetime.now()

        try:
            logger.info(f"🔧 Executando ferramenta MCP: {tool_name}")

            if tool_name == "import_openapi":
                result = await self._execute_import_openapi(tool_args)
            else:
                raise ValueError(f"Ferramenta MCP não suportada: {tool_name}")

            # Atualizar métricas
            self.execution_count += 1
            self.last_execution_time = datetime.now()

            execution_time = (datetime.now() - start_time).total_seconds()
            logger.info(f"✅ Ferramenta MCP executada em {execution_time:.2f}s")

            return result

        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            logger.error(f"❌ Erro na ferramenta MCP {tool_name}: {str(e)} ({execution_time:.2f}s)")
            raise

    async def _execute_import_openapi(self, args: Dict[str, Any]) -> str:
        """
        Executa a ferramenta import_openapi.

        Args:
            args: Argumentos da ferramenta

        Returns:
            Resultado formatado
        """
        from app.mcp.schemas import ImportOpenAPIInput

        # Preparar input
        input_data = ImportOpenAPIInput(**args)

        # Executar via MCP
        result = await self.mcp_handler.import_openapi(input_data)

        # Formatar resposta
        response = f"""
✅ **OpenAPI Importado com Sucesso!**

**Integration Name:** {result.integration_name}
**Mode:** {input_data.mode}
**Endpoints:** {result.metadata.get('endpoints_count', 'N/A')}
**Auth Mode:** {result.metadata.get('auth_mode', 'N/A')}

**YAML Gerado:**
```yaml
{result.yaml_content}
```

**Metadata:**
- Version: {result.metadata.get('version', 'N/A')}
- Title: {result.metadata.get('title', 'N/A')}
- Base URL: {result.metadata.get('base_url', 'N/A')}
- Saved to File: {result.metadata.get('saved_to_file', False)}
- File Path: {result.metadata.get('file_path', 'N/A')}
"""

        return response.strip()

    async def import_openapi_direct(
        self, 
        mode: str, 
        query: Dict[str, Any], 
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Importa OpenAPI diretamente e retorna resultado como dicionário.
        
        Args:
            mode: Modo de importação (json, url, domain)
            query: Query com dados específicos do modo
            user_id: ID do usuário NextAuth (opcional, para tracking)
            
        Returns:
            Dicionário com resultado da importação (síncrono ou assíncrono)
        """
        from app.mcp.schemas import ImportOpenAPIInput
        
        try:
            # Preparar input com user_id
            input_data = ImportOpenAPIInput(
                mode=mode, 
                query=query,
                user_id=user_id  # Adicionar user_id ao input
            )
            
            # Executar via MCP
            result = await self.mcp_handler.import_openapi(input_data)
            
            # Retornar como dicionário com user_id nos metadados
            metadata = result.metadata.copy() if result.metadata else {}
            if user_id:
                metadata["user_id"] = user_id
            
            # Verificar se é modo assíncrono
            if result.async_mode:
                return {
                    "success": result.success,
                    "async": True,
                    "job_id": result.job_id,
                    "status": result.status,
                    "metadata": metadata,
                    "message": result.message
                }
            else:
                return {
                    "success": result.success,
                    "integration_name": result.integration_name or "",
                    "yaml_content": result.yaml_content or "",
                    "metadata": metadata,
                    "message": result.message
                }
            
        except Exception as e:
            logger.exception(f"❌ Erro no import_openapi_direct: {str(e)}")
            return {
                "success": False,
                "integration_name": "",
                "yaml_content": "",
                "metadata": {},
                "error": str(e)
            }

    def get_supported_tools(self) -> list[str]:
        """
        Retorna lista de ferramentas suportadas.

        Returns:
            Lista de nomes de ferramentas
        """
        return ["import_openapi"]

    def get_stats(self) -> Dict[str, Any]:
        """
        Retorna estatísticas do handler MCP.

        Returns:
            Estatísticas de uso
        """
        return {
            "execution_count": self.execution_count,
            "last_execution": self.last_execution_time.isoformat() if self.last_execution_time else None,
            "supported_tools": self.get_supported_tools()
        }
