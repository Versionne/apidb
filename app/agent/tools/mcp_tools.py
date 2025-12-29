"""
Ferramentas MCP para o Agente

Ferramentas LangChain que se integram com o sistema MCP.
"""
import logging
from typing import Dict, Any, List
from langchain_core.tools import StructuredTool

logger = logging.getLogger(__name__)


async def import_openapi_tool(
    mode: str,
    query: Dict[str, Any],
    integration_name: str = None,
    display_name: str = None,
    categories: List[str] = None,
    user_id: str = None
) -> str:
    """
    Ferramenta para importar especificações OpenAPI.

    Args:
        mode: Modo de importação ('json', 'url', 'domain')
        query: Dados da query baseada no modo
        integration_name: Nome da integração (opcional)
        display_name: Nome de exibição (opcional)
        categories: Lista de categorias (opcional)
        user_id: ID do usuário para tracking (opcional, obtido do contexto se não fornecido)

    Returns:
        Resultado da importação formatado
    """
    try:
        # Se user_id não foi fornecido, tentar obter do contexto
        if user_id is None:
            from app.agent.core.context_vars import get_current_user_id
            user_id = get_current_user_id()
        
        logger.info(f"🔧 Executando import_openapi com mode={mode}, user_id={user_id}")

        from app.mcp.schemas import ImportOpenAPIInput
        from app.mcp.handler import MCPHandler

        # Preparar input com user_id
        input_data = ImportOpenAPIInput(
            mode=mode,
            query=query,
            integration_name=integration_name,
            display_name=display_name,
            categories=categories or [],
            user_id=user_id  # ✅ Adicionar user_id (do contexto ou parâmetro)
        )

        # Executar via MCP (passar user_id para autenticação interna)
        mcp_handler = MCPHandler(user_id=user_id)
        result = await mcp_handler.import_openapi(input_data)

        # Formatar resposta
        response = f"""
✅ **OpenAPI Importado com Sucesso!**

**Integration Name:** {result.integration_name}
**Mode:** {mode}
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
"""

        logger.info(f"✅ Import OpenAPI concluído: {result.integration_name}")
        return response.strip()

    except Exception as e:
        logger.exception(f"❌ Erro no import_openapi: {str(e)}")
        return f"❌ **Erro ao importar OpenAPI:** {str(e)}"


# Definir schema de entrada
from pydantic import BaseModel, Field
from typing import Optional


class ImportOpenAPIInput(BaseModel):
    """Schema de entrada para a ferramenta ImportOpenAPI."""
    mode: str = Field(
        description="Modo de importação: 'json', 'url', ou 'domain'"
    )
    query: Dict[str, Any] = Field(
        description="""
        Dados da query baseada no modo escolhido:
        - Se mode='json': {"openapi_spec": {objeto OpenAPI completo}}
        - Se mode='url': {"url": "https://api.example.com/openapi.json"}
        - Se mode='domain': {"domain": "https://api.example.com"}
        """
    )
    integration_name: Optional[str] = Field(default=None, description="Nome da integração (opcional)")
    display_name: Optional[str] = Field(default=None, description="Nome de exibição (opcional)")
    categories: Optional[List[str]] = Field(default=None, description="Lista de categorias (opcional)")
    user_id: Optional[str] = Field(default=None, description="ID do usuário para tracking (injetado automaticamente pelo sistema)")


# Criar ferramenta StructuredTool
ImportOpenAPITool = StructuredTool.from_function(
    func=import_openapi_tool,
    name="import_openapi",
    coroutine=import_openapi_tool,  # Função async
    description="""
    Importa e transforma especificação OpenAPI em YAML customizado usando IA.

    IMPORTANTE: Esta ferramenta sempre requer 'mode' E 'query'.

    Exemplos de uso correto:
    
    1. Para importar de DOMÍNIO (auto-discovery):
       mode="domain"
       query={"domain": "https://api.example.com"}
    
    2. Para importar de URL específica:
       mode="url"
       query={"url": "https://api.example.com/openapi.json"}
    
    3. Para processar JSON OpenAPI direto:
       mode="json"
       query={"openapi_spec": {objeto OpenAPI completo}}

    A ferramenta detecta automaticamente:
    - Métodos de autenticação (API Key, OAuth2, Bearer)
    - Padrões de paginação (offset, cursor, page)
    - Sincronização incremental
    - Chaves primárias
    - Gera YAML customizado pronto para integração
    """,
    args_schema=ImportOpenAPIInput,
)


def get_mcp_tools() -> List[StructuredTool]:
    """
    Retorna lista de ferramentas MCP disponíveis.

    Returns:
        Lista de ferramentas LangChain
    """
    from app.agent.tools.conversational_openapi_tool import ConversationalOpenAPITool
    from app.agent.tools.openapi_integration_tool import OpenAPIIntegrationTool
    from app.agent.tools.openapi_status_tool import OpenAPIStatusTool
    from app.agent.tools.web_documentation_tool import WebDocumentationTool
    from app.agent.tools.document_search_tool import DocumentSearchTool

    return [
        ImportOpenAPITool,
        ConversationalOpenAPITool,
        OpenAPIIntegrationTool,
        OpenAPIStatusTool,
        WebDocumentationTool,
        DocumentSearchTool,
    ]


def get_tool_names() -> List[str]:
    """
    Retorna nomes das ferramentas disponíveis.

    Returns:
        Lista de nomes
    """
    return [tool.name for tool in get_mcp_tools()]
