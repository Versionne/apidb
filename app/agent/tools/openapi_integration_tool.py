"""
Ferramenta de Integração OpenAPI

Conecta o sistema conversacional com as ferramentas MCP existentes
para processamento avançado com IA.
"""
import logging
import json
from typing import Dict, Any, Optional
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.agent.tools.conversational_openapi_tool import get_session_builder
from app.mcp.schemas import ImportOpenAPIInput
from app.mcp.handler import MCPHandler
from app.agent.core.context_vars import get_current_user_id

logger = logging.getLogger(__name__)


class OpenAPIIntegrationInput(BaseModel):
    """Schema de entrada para integração OpenAPI."""
    session_id: Optional[str] = Field(
        default=None,
        description="ID da sessão conversacional (se vem do conversational_openapi)"
    )
    openapi_json: Optional[str] = Field(
        default=None,
        description="JSON da especificação OpenAPI (se fornecido diretamente)"
    )
    integration_name: Optional[str] = Field(
        default=None,
        description="Nome da integração personalizado"
    )
    display_name: Optional[str] = Field(
        default=None,
        description="Nome de exibição personalizado"
    )
    categories: Optional[list] = Field(
        default=None,
        description="Categorias da integração"
    )
    enhance_with_ai: bool = Field(
        default=True,
        description="Se deve processar com IA para melhorias automáticas"
    )


async def openapi_integration_tool(
    session_id: Optional[str] = None,
    openapi_json: Optional[str] = None,
    integration_name: Optional[str] = None,
    display_name: Optional[str] = None,
    categories: Optional[list] = None,
    enhance_with_ai: bool = True
) -> str:
    """
    Integra especificação OpenAPI criada conversacionalmente com processamento MCP.
    
    Args:
        session_id: ID da sessão conversacional
        openapi_json: JSON da especificação (alternativo ao session_id)
        integration_name: Nome da integração
        display_name: Nome de exibição
        categories: Categorias
        enhance_with_ai: Se deve processar com IA
        
    Returns:
        Resultado do processamento formatado
    """
    try:
        logger.info(f"🔗 Integrando OpenAPI - Session: {session_id}, Enhance: {enhance_with_ai}")
        
        # Obter especificação OpenAPI
        openapi_spec = None
        source = "unknown"
        
        if session_id:
            # Obter da sessão conversacional
            builder = get_session_builder(session_id)
            if not builder:
                # Tentar usar a sessão mais recente automaticamente
                import os
                import tempfile
                sessions_dir = os.path.join(tempfile.gettempdir(), "verssione_sessions")
                available_sessions = []
                try:
                    if os.path.exists(sessions_dir):
                        # Ordenar por data de modificação (mais recente primeiro)
                        session_files = [(f, os.path.getmtime(os.path.join(sessions_dir, f)))
                                        for f in os.listdir(sessions_dir) if f.endswith('.json')]
                        session_files.sort(key=lambda x: x[1], reverse=True)
                        available_sessions = [f.replace('.json', '') for f, _ in session_files]
                except:
                    pass

                # Se há exatamente UMA sessão disponível, usar ela automaticamente
                if len(available_sessions) == 1:
                    fallback_session_id = available_sessions[0]
                    builder = get_session_builder(fallback_session_id)
                    if builder:
                        logger.info(f"⚠️ Sessão {session_id} não encontrada, usando {fallback_session_id} automaticamente")
                        session_id = fallback_session_id  # Usar a sessão disponível
                    else:
                        return f"❌ **Sessão não encontrada:** `{session_id}` não existe ou expirou.\n\n**Nenhuma sessão válida disponível.** Você deve fazer um NOVO scraping da URL antes de salvar."
                elif available_sessions:
                    return f"❌ **Sessão não encontrada:** `{session_id}` não existe ou expirou.\n\n**Sessões disponíveis:** {', '.join(available_sessions)}\n\n**Use a sessão mais recente:** `{available_sessions[0]}`"
                else:
                    return f"❌ **Sessão não encontrada:** `{session_id}` não existe ou expirou.\n\n**Nenhuma sessão disponível.** Você deve fazer um NOVO scraping da URL antes de salvar."
            
            openapi_spec = builder.get_current_spec()
            source = "dados extraídos"
            
            # Usar dados da sessão se não fornecidos
            if not integration_name:
                integration_name = openapi_spec.get("info", {}).get("title", "").lower().replace(" ", "_")
            if not display_name:
                display_name = openapi_spec.get("info", {}).get("title", "API")
                
        elif openapi_json:
            # Parsear JSON fornecido
            try:
                openapi_spec = json.loads(openapi_json)
                source = "JSON fornecido"
            except json.JSONDecodeError as e:
                return f"❌ **JSON inválido:** {str(e)}"
        else:
            return "❌ **Erro:** Não encontrei dados para salvar. Primeiro me envie um link de documentação ou arquivo OpenAPI."
        
        # Validar especificação
        if not openapi_spec:
            return "❌ **Erro:** Especificação OpenAPI vazia ou inválida."
            
        if not openapi_spec.get("paths"):
            return "❌ **Erro:** Especificação deve ter pelo menos um endpoint definido."
        
        # Preparar dados para processamento MCP
        if not integration_name:
            integration_name = openapi_spec.get("info", {}).get("title", "api").lower().replace(" ", "_")
        if not display_name:
            display_name = openapi_spec.get("info", {}).get("title", "API")
        if not categories:
            categories = ["api", "custom"]
            
        logger.info(f"📋 Processando especificação de {source}")
        
        # Se não deve processar com IA, apenas retornar a especificação
        if not enhance_with_ai:
            return f"""
✅ **Integração Criada!**

**Nome:** {display_name}

**Especificação:**
```json
{json.dumps(openapi_spec, indent=2, ensure_ascii=False)}
```

**Estatísticas:**
- Endpoints: {len(openapi_spec.get('paths', {}))}
- Schemas: {len(openapi_spec.get('components', {}).get('schemas', {}))}
- Security Schemes: {len(openapi_spec.get('components', {}).get('securitySchemes', {}))}

💡 **Dica:** Posso processar com IA para detectar padrões automaticamente se preferir!
"""
        
        # Processar com IA via MCP
        try:
            # Obter user_id do contexto
            user_id = get_current_user_id()
            logger.info(f"🔐 Processando com user_id: {user_id}")
            
            # Preparar input para MCP
            mcp_input = ImportOpenAPIInput(
                mode="json",
                query={"openapi_spec": openapi_spec},
                integration_name=integration_name,
                display_name=display_name,
                categories=categories,
                user_id=user_id  # ✅ Adicionar user_id do contexto
            )
            
            # Executar processamento MCP
            # Passar user_id para autenticação interna
            mcp_handler = MCPHandler(user_id=user_id)
            result = await mcp_handler.import_openapi(mcp_input)
            
            # Formatar resposta completa
            response = f"""
🎉 **Integração Salva com Sucesso!**

**Nome:** {display_name}

## 🤖 Informações Detectadas:

**Autenticação:** {result.metadata.get('auth_mode', 'Não detectada')}
**Paginação:** {result.metadata.get('pagination_detected', 'Não detectada')}
**Base URL:** {result.metadata.get('base_url', 'N/A')}

## 📊 Estatísticas:
- **Endpoints:** {result.metadata.get('endpoints_count', 'N/A')}
- **Versão:** {result.metadata.get('version', 'N/A')}

## 📝 YAML Gerado:
```yaml
{result.yaml_content}
```

✨ **Sua integração está pronta para uso!**
"""
            
            logger.info(f"✅ Processamento MCP concluído: {result.integration_name}")
            return response.strip()
            
        except Exception as e:
            logger.exception(f"❌ Erro no processamento MCP: {str(e)}")

            # Fallback: retornar especificação sem processamento IA
            return f"""
⚠️ **Houve um problema ao salvar, mas os dados estão válidos**

**Nome:** {display_name}

**Especificação:**
```json
{json.dumps(openapi_spec, indent=2, ensure_ascii=False)}
```

💡 Você pode copiar essa especificação e usar diretamente se preferir.
"""
            
    except Exception as e:
        logger.exception(f"❌ Erro na integração OpenAPI: {str(e)}")
        return "❌ **Ocorreu um erro inesperado.** Por favor, tente novamente ou me envie os dados de outra forma."


# Criar ferramenta StructuredTool
OpenAPIIntegrationTool = StructuredTool.from_function(
    func=openapi_integration_tool,
    name="openapi_integration",
    coroutine=openapi_integration_tool,  # Função async
    description="""
    Integra especificações OpenAPI criadas conversacionalmente com processamento avançado de IA.
    
    **IMPORTANTE: Você DEVE fornecer session_id OU openapi_json (pelo menos um deles)!**
    
    **Casos de Uso:**
    1. **Após Conversação:** Processar especificação criada com `conversational_openapi`
       - Use: session_id="sua-sessao-id"
    
    2. **JSON Direto:** Processar especificação OpenAPI fornecida diretamente
       - Use: openapi_json='{"openapi":"3.0.0",...}'
    
    **Exemplos de Uso Correto:**
    
    1. Processar sessão conversacional:
       session_id="user123"
       enhance_with_ai=true
    
    2. Processar JSON direto:
       openapi_json='{"openapi":"3.0.0","info":{...},"paths":{...}}'
       enhance_with_ai=true
    
    **Parâmetros:**
    - `session_id`: ID da sessão conversacional (use este se criou com conversational_openapi)
    - `openapi_json`: String JSON da especificação OpenAPI completa (alternativo ao session_id)
    - `integration_name`: Nome customizado da integração (opcional)
    - `display_name`: Nome de exibição (opcional)
    - `categories`: Lista de categorias (opcional)
    - `enhance_with_ai`: true para processamento IA com detecção de padrões (padrão: true)
    
    **Benefícios do Processamento IA (enhance_with_ai=true):**
    - Detecção automática de autenticação (API Key, OAuth2, Bearer)
    - Identificação de padrões de paginação (offset, cursor, page)
    - Sugestão de chaves primárias
    - Configuração de rate limiting
    - Otimização da estrutura
    - Gera YAML customizado pronto para integração
    """,
    args_schema=OpenAPIIntegrationInput,
)
