"""
Document Search Tool - Entrega 3: Sistema RAG

Ferramenta para busca semântica em documentos indexados.
Permite ao agente consultar a base de conhecimento (RAG).
"""
import logging
from typing import Dict, Any, List, Optional
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class DocumentSearchInput(BaseModel):
    """Schema de entrada para busca de documentos."""
    query: str = Field(
        description="Pergunta ou termo de busca para encontrar documentos relevantes"
    )
    limit: int = Field(
        default=5,
        description="Número máximo de documentos a retornar (1-10)",
        ge=1,
        le=10
    )
    organization_id: Optional[str] = Field(
        default=None,
        description="ID da organização para filtrar documentos (injetado automaticamente)"
    )


async def search_documents_tool(
    query: str,
    limit: int = 5,
    organization_id: Optional[str] = None
) -> str:
    """
    Busca documentos relevantes na base de conhecimento usando busca semântica.

    Args:
        query: Pergunta ou termo de busca
        limit: Número máximo de resultados (1-10)
        organization_id: ID da organização para filtrar

    Returns:
        Documentos relevantes formatados
    """
    try:
        # Obtém organization_id do contexto se não fornecido
        if organization_id is None:
            try:
                from app.agent.core.context_vars import get_current_organization_id
                organization_id = get_current_organization_id()
            except Exception:
                pass

        logger.info(f"🔍 Buscando documentos: query='{query[:50]}...', limit={limit}, org={organization_id}")

        from app.services.vector_store_service import VectorStoreService
        from app.factories.embedding_factory import EmbeddingFactory

        # Instancia o serviço
        vector_store = VectorStoreService(EmbeddingFactory.create())

        # Prepara filtros
        filter_conditions = {}
        if organization_id:
            filter_conditions["organization_id"] = organization_id

        # Executa busca semântica
        results = await vector_store.search_documents(
            query=query,
            collection_name="documents",
            limit=limit,
            filter_conditions=filter_conditions if filter_conditions else None
        )

        if not results:
            logger.info("📭 Nenhum documento encontrado")
            return """
❌ **Nenhum documento encontrado**

Não encontrei documentos relevantes para sua pergunta na base de conhecimento.

**Sugestões:**
- Verifique se há documentos carregados na aba "Arquivos"
- Tente reformular sua pergunta com termos diferentes
- Faça upload de documentos relevantes para a consulta
"""

        # Formata resultados
        response_parts = [
            f"📚 **Encontrados {len(results)} documento(s) relevante(s):**\n"
        ]

        for i, doc in enumerate(results, 1):
            # Qdrant client retorna "metadata" (não "payload")
            payload = doc.get("metadata", {})
            score = doc.get("score", 0)

            file_name = payload.get("file_name", "Documento sem nome")
            content = payload.get("content", "")
            file_type = payload.get("file_type", "unknown")
            chunk_index = payload.get("chunk_index", 0)

            # Trunca conteúdo se muito longo
            max_content_len = 500
            if len(content) > max_content_len:
                content = content[:max_content_len] + "..."

            # Calcula relevância percentual
            relevance = f"{score * 100:.1f}%" if score else "N/A"

            response_parts.append(f"""
---
### {i}. {file_name} (Trecho {chunk_index + 1})
**Tipo:** {file_type} | **Relevância:** {relevance}

**Conteúdo:**
> {content}
""")

        response_parts.append("""
---
💡 *Use estas informações para responder à pergunta do usuário.*
""")

        logger.info(f"✅ Busca concluída: {len(results)} documentos encontrados")
        return "\n".join(response_parts)

    except Exception as e:
        logger.exception(f"❌ Erro na busca de documentos: {str(e)}")
        return f"❌ **Erro ao buscar documentos:** {str(e)}"


# Criar ferramenta StructuredTool
DocumentSearchTool = StructuredTool.from_function(
    func=search_documents_tool,
    name="search_documents",
    coroutine=search_documents_tool,
    description="""
    Busca documentos relevantes na base de conhecimento (RAG).

    Use esta ferramenta quando o usuário:
    - Perguntar sobre conteúdo de documentos carregados
    - Quiser informações de PDFs, Word, planilhas ou outros arquivos
    - Solicitar dados que podem estar em documentos da organização
    - Fizer perguntas que requerem consulta à base de conhecimento

    A busca é semântica (entende o significado, não apenas palavras-chave).

    Exemplos de uso:
    - "O que diz o contrato sobre pagamento?" → search_documents(query="termos de pagamento contrato")
    - "Quais são os requisitos do projeto?" → search_documents(query="requisitos do projeto")
    - "Encontre informações sobre vendas do Q3" → search_documents(query="vendas terceiro trimestre Q3")

    Após receber os resultados, use as informações para formular uma resposta
    completa e contextualizada ao usuário.
    """,
    args_schema=DocumentSearchInput,
)
