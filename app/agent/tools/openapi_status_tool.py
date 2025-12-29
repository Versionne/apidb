"""
Ferramenta de Status OpenAPI

Permite visualizar o estado atual da especificação OpenAPI em construção
sem precisar usar a ferramenta conversacional.
"""
import logging
from typing import Optional
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.agent.tools.conversational_openapi_tool import get_session_builder

logger = logging.getLogger(__name__)


class OpenAPIStatusInput(BaseModel):
    """Schema de entrada para status OpenAPI."""
    session_id: str = Field(description="ID da sessão conversacional")
    format: str = Field(
        default="json",
        description="Formato de saída: 'json', 'yaml', 'stats', ou 'progress'"
    )


async def openapi_status_tool(
    session_id: str,
    format: str = "json"
) -> str:
    """
    Mostra o status atual da especificação OpenAPI em construção.
    
    Args:
        session_id: ID da sessão conversacional
        format: Formato de saída (json, yaml, stats, progress)
        
    Returns:
        Status formatado da especificação OpenAPI
    """
    try:
        logger.info(f"📊 Consultando status OpenAPI - Session: {session_id}, Format: {format}")
        
        # Obter builder da sessão
        builder = get_session_builder(session_id)
        if not builder:
            return f"❌ **Sessão não encontrada:** {session_id}\n\nUse `conversational_openapi` primeiro para criar uma especificação."
        
        # Processar formato solicitado
        if format.lower() == "json":
            json_spec = builder.builder.get_json(indent=2)
            return f"""
📄 **JSON OpenAPI Atual - Sessão {session_id}:**

```json
{json_spec}
```
"""
        
        elif format.lower() == "yaml":
            yaml_spec = builder.builder.get_yaml()
            return f"""
📄 **YAML OpenAPI Atual - Sessão {session_id}:**

```yaml
{yaml_spec}
```
"""
        
        elif format.lower() == "stats":
            stats = builder.builder.get_stats()
            return f"""
📊 **Estatísticas OpenAPI - Sessão {session_id}:**

**Informações Básicas:**
- **Título:** {stats['title']}
- **Versão:** {stats['version']}
- **Versão OpenAPI:** {stats['openapi_version']}

**Contadores:**
- **Endpoints:** {stats['endpoints_count']}
- **Schemas:** {stats['schemas_count']}
- **Paths:** {stats['paths_count']}
- **Tags:** {stats['tags_count']}
- **Security Schemes:** {stats['security_schemes_count']}

**Metadados:**
- **Criado em:** {stats['creation_timestamp']}
"""
        
        elif format.lower() == "progress":
            progress = builder.get_progress()
            stats = builder.builder.get_stats()
            
            return f"""
🎯 **Progresso da Construção - Sessão {session_id}:**

**Progresso Geral:** {progress['progress_percentage']:.1f}%

**Etapa Atual:** {progress['current_step']}

**Etapas Concluídas:** {', '.join(progress['completed_steps']) if progress['completed_steps'] else 'Nenhuma'}

**Próximas Etapas:** {', '.join(progress['remaining_steps']) if progress['remaining_steps'] else 'Nenhuma'}

**Especificação Atual:**
- **Título:** {stats['title']}
- **Endpoints:** {stats['endpoints_count']}
- **Schemas:** {stats['schemas_count']}

**Próxima Pergunta:**
{builder.get_next_question()}
"""
        
        else:
            return f"❌ **Formato inválido:** {format}\n\nFormatos suportados: json, yaml, stats, progress"
            
    except Exception as e:
        logger.exception(f"❌ Erro ao consultar status OpenAPI: {str(e)}")
        return f"❌ **Erro:** {str(e)}"


# Criar ferramenta StructuredTool
OpenAPIStatusTool = StructuredTool.from_function(
    func=openapi_status_tool,
    name="openapi_status",
    coroutine=openapi_status_tool,  # Função async
    description="""
    Consulta o status atual da especificação OpenAPI em construção.
    
    **Casos de Uso:**
    - Ver JSON/YAML atual sem continuar a conversa
    - Consultar estatísticas da especificação
    - Verificar progresso da construção
    - Obter próxima pergunta sem responder
    
    **Formatos Disponíveis:**
    - `json`: Mostra especificação OpenAPI em JSON
    - `yaml`: Mostra especificação OpenAPI em YAML  
    - `stats`: Estatísticas detalhadas (endpoints, schemas, etc.)
    - `progress`: Progresso da construção conversacional
    
    **Exemplo de Uso:**
    ```
    # Ver JSON atual
    openapi_status(session_id="user123", format="json")
    
    # Ver progresso
    openapi_status(session_id="user123", format="progress")
    ```
    
    **Nota:** Requer sessão ativa criada com `conversational_openapi`.
    """,
    args_schema=OpenAPIStatusInput,
)
