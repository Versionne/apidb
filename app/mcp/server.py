"""
MCP Server

Expõe ferramentas para agentes LLM via Model Context Protocol.
"""
import asyncio
import logging
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from app.mcp.schemas import ImportOpenAPIInput, ImportOpenAPIOutput
from app.mcp.handler import MCPHandler
from app.configs.settings import mcp_settings

logger = logging.getLogger(__name__)


# Criar server MCP
mcp_server = Server(mcp_settings.mcp_server_name)


@mcp_server.list_tools()
async def list_tools() -> list[Tool]:
    """
    Lista ferramentas disponíveis no MCP Server.
    
    Returns:
        Lista de tools disponíveis
    """
    return [
        Tool(
            name="import_openapi",
            description="""
            Importa e transforma especificação OpenAPI em YAML customizado usando IA.
            
            Esta ferramenta permite importar APIs REST de 4 formas:
            
            1. **json**: Envia especificação OpenAPI diretamente no body
               - query: {"openapi": "3.1.0", "info": {...}, "paths": {...}}
            
            2. **url**: Busca OpenAPI de uma URL específica
               - query: {"url": "https://api.example.com/openapi.json"}
            
            3. **domain**: Auto-discovery (tenta 25 endpoints comuns)
               - query: {"domain": "https://api.example.com"}
            
            4. **file**: Upload de arquivo (NÃO SUPORTADO via MCP)
            
            A ferramenta usa IA (LLM) para:
            - Detectar autenticação (API Key, OAuth2, Bearer, etc.)
            - Identificar paginação (offset, cursor, page)
            - Detectar sincronização incremental
            - Extrair chaves primárias
            - Gerar YAML customizado para integração
            
            Retorna:
            - success: bool
            - integration_name: string
            - yaml_content: string (YAML customizado)
            - metadata: objeto com detalhes da transformação
            """,
            inputSchema={
                "type": "object",
                "properties": {
                    "mode": {
                        "type": "string",
                        "enum": ["json", "url", "domain"],
                        "description": "Modo de importação"
                    },
                    "query": {
                        "type": "object",
                        "description": "Body da requisição (varia por mode)"
                    },
                    "integration_name": {
                        "type": "string",
                        "description": "Nome da integração (opcional)"
                    },
                    "display_name": {
                        "type": "string",
                        "description": "Nome de exibição (opcional)"
                    },
                    "categories": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Categorias (opcional)"
                    }
                },
                "required": ["mode", "query"]
            }
        )
    ]


@mcp_server.call_tool()
async def call_tool(name: str, arguments: Any) -> list[TextContent]:
    """
    Executa ferramenta do MCP Server.
    
    Args:
        name: Nome da ferramenta
        arguments: Argumentos da ferramenta
        
    Returns:
        Resultado da execução
    """
    if name != "import_openapi":
        raise ValueError(f"Ferramenta desconhecida: {name}")
    
    try:
        # Validar input
        input_data = ImportOpenAPIInput(**arguments)
        
        # Processar requisição
        # Para MCP Server externo, não temos user_id
        # Estas requisições precisarão ser autenticadas externamente ou tornar o endpoint público
        handler = MCPHandler()
        result = await handler.import_openapi(input_data)
        
        # Formatar resposta
        response_text = f"""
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
        
        return [TextContent(type="text", text=response_text.strip())]
        
    except Exception as e:
        logger.exception(f"❌ Tool execution error: {str(e)}")
        error_text = f"❌ **Erro ao importar OpenAPI:** {str(e)}"
        return [TextContent(type="text", text=error_text)]


async def run_mcp_server():
    """
    Executa MCP Server via stdio.
    
    Usado quando ENABLE_MCP_SERVER=true
    """
    logger.info(f"🚀 Starting MCP Server: {mcp_settings.mcp_server_name}")
    logger.info(f"📡 API Base URL: {mcp_settings.api_base_url}")
    
    async with stdio_server() as (read_stream, write_stream):
        await mcp_server.run(
            read_stream,
            write_stream,
            mcp_server.create_initialization_options()
        )


def main():
    """Entry point para MCP Server."""
    if not mcp_settings.enable_mcp_server:
        logger.warning("⚠️  MCP Server desabilitado. Configure ENABLE_MCP_SERVER=true")
        return
    
    asyncio.run(run_mcp_server())


if __name__ == "__main__":
    # Configurar logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    main()

