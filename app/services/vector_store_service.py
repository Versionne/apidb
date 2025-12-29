"""
Vector Store Service

Serviço que combina embeddings + Qdrant para armazenamento vetorial.
Otimizado para lidar com YAMLs grandes através de chunking inteligente.
"""
import logging
from typing import Dict, Any, List, Optional
import hashlib
import uuid
import tiktoken

from app.interfaces.embedding_provider import IEmbeddingProvider
from app.implementations.vector_stores.qdrant_client import get_qdrant_client

logger = logging.getLogger(__name__)

# Limite seguro de tokens para embeddings (deixa margem de segurança)
MAX_EMBEDDING_TOKENS = 8000  # OpenAI ada-002 suporta 8191, usamos 8000 para segurança


class VectorStoreService:
    """Serviço para operações com vector store."""

    def __init__(self, embedding_provider: IEmbeddingProvider):
        self.embedding_provider = embedding_provider
        try:
            self.tokenizer = tiktoken.get_encoding("cl100k_base")  # Encoding usado pelo ada-002
        except Exception as e:
            logger.warning(f"⚠️ Não foi possível carregar tokenizer: {e}. Usando estimativa simples.")
            self.tokenizer = None
    
    def _count_tokens(self, text: str) -> int:
        """Conta o número de tokens em um texto."""
        if self.tokenizer:
            return len(self.tokenizer.encode(text))
        else:
            # Estimativa aproximada: 1 token ≈ 4 caracteres
            return len(text) // 4
    
    def _create_yaml_summary(self, yaml_content: str, max_tokens: int = MAX_EMBEDDING_TOKENS) -> str:
        """
        Cria um resumo do YAML para embedding quando o original é muito grande.
        
        Estratégia:
        - Pega apenas as primeiras N linhas (metadados principais)
        - Adiciona lista de endpoints
        - Remove detalhes de cada endpoint
        """
        lines = yaml_content.split('\n')
        summary_lines = []
        endpoints_section = False
        endpoint_count = 0
        
        for i, line in enumerate(lines):
            # Sempre inclui as primeiras 50 linhas (cabeçalho e metadados)
            if i < 50:
                summary_lines.append(line)
                continue
            
            # Detecta início de seção de endpoints/syncs
            if 'syncs:' in line or 'paths:' in line:
                endpoints_section = True
                summary_lines.append(line)
                continue
            
            # Se estiver na seção de endpoints, só pega o nome do endpoint (não os detalhes)
            if endpoints_section:
                # Identifica linhas que são nomes de endpoints (começam com '  /' ou '  - ')
                if line.strip().startswith('/') or (line.startswith('  ') and ':' in line and not line.startswith('    ')):
                    summary_lines.append(line)
                    endpoint_count += 1
                    # Para por aqui se já temos muitos endpoints listados
                    if endpoint_count > 100:
                        summary_lines.append(f"  ... (e mais {len(lines) - i} linhas com detalhes de endpoints)")
                        break
        
        summary = '\n'.join(summary_lines)
        
        # Verifica se o resumo ainda é muito grande
        if self._count_tokens(summary) > max_tokens:
            # Trunca mais agressivamente
            logger.warning(f"⚠️ Resumo ainda muito grande, truncando para {max_tokens} tokens")
            if self.tokenizer:
                tokens = self.tokenizer.encode(summary)[:max_tokens]
                summary = self.tokenizer.decode(tokens)
            else:
                # Estimativa: 4 chars por token
                summary = summary[:max_tokens * 4]
        
        return summary

    async def store_yaml_spec(
        self,
        yaml_content: str,
        metadata: Dict[str, Any],
        integration_name: str
    ) -> str:
        """
        Armazena especificação YAML no vector store.
        
        Para YAMLs grandes (>8000 tokens), cria um resumo para embedding
        mas mantém o conteúdo completo nos metadados.

        Args:
            yaml_content: Conteúdo do YAML
            metadata: Metadados da especificação
            integration_name: Nome da integração

        Returns:
            ID do ponto armazenado
        """
        try:
            # Gera hash do conteúdo para ID consistente
            content_hash = hashlib.sha256(yaml_content.encode()).hexdigest()
            
            # Gera UUID válido baseado no namespace e conteúdo
            # Usa UUID5 para garantir consistência (mesmo conteúdo = mesmo UUID)
            namespace = uuid.UUID('6ba7b810-9dad-11d1-80b4-00c04fd430c8')  # Namespace DNS padrão
            point_id = str(uuid.uuid5(namespace, f"{integration_name}_{content_hash}"))

            # Verifica tamanho do YAML
            token_count = self._count_tokens(yaml_content)
            logger.info(f"📊 YAML size: {token_count} tokens, {len(yaml_content)} chars")
            
            embedding_content = yaml_content
            used_summary = False
            
            if token_count > MAX_EMBEDDING_TOKENS:
                logger.warning(
                    f"⚠️ YAML muito grande ({token_count} tokens). "
                    f"Criando resumo para embedding (max: {MAX_EMBEDDING_TOKENS} tokens)"
                )
                embedding_content = self._create_yaml_summary(yaml_content, MAX_EMBEDDING_TOKENS)
                used_summary = True
                logger.info(f"📝 Resumo criado: {self._count_tokens(embedding_content)} tokens")

            # Gera embedding do conteúdo (original ou resumo)
            try:
                embeddings = await self.embedding_provider.generate_embeddings([embedding_content])
                embedding = embeddings[0]
            except Exception as e:
                logger.error(f"❌ Erro ao gerar embedding: {e}")
                # Se ainda falhar, tenta com um resumo ainda menor
                if not used_summary:
                    logger.warning("🔄 Tentando novamente com resumo...")
                    embedding_content = self._create_yaml_summary(yaml_content, MAX_EMBEDDING_TOKENS // 2)
                    embeddings = await self.embedding_provider.generate_embeddings([embedding_content])
                    embedding = embeddings[0]
                    used_summary = True
                else:
                    raise

            # Adiciona metadados do embedding + conteúdo YAML completo
            enriched_metadata = {
                **metadata,
                "integration_name": integration_name,
                "yaml_content": yaml_content,  # ✅ Sempre salva YAML completo nos metadados
                "content_type": "yaml_spec",
                "content_hash": content_hash,
                "embedding_model": "openai-ada-002",
                "stored_at": "auto_generated",
                "active": False,
                "token_count": token_count,
                "used_summary_for_embedding": used_summary,  # Flag indicando se usou resumo
                "yaml_size_bytes": len(yaml_content.encode('utf-8'))
            }

            # Armazena no Qdrant
            stored_id = get_qdrant_client().store_embedding(
                embedding=embedding,
                metadata=enriched_metadata,
                point_id=point_id
            )

            if used_summary:
                logger.info(
                    f"✅ YAML spec stored in vector DB: {integration_name} "
                    f"(usado resumo para embedding, conteúdo completo nos metadados)"
                )
            else:
                logger.info(f"✅ YAML spec stored in vector DB: {integration_name}")
            
            return stored_id

        except Exception as e:
            logger.error(f"❌ Error storing YAML spec: {e}")
            raise

    async def store_file_batch(
        self,
        files_data: List[Dict[str, Any]]
    ) -> List[str]:
        """
        Armazena múltiplos arquivos no vector store.

        Args:
            files_data: Lista com dados dos arquivos
                        [{"content": str, "filename": str, "metadata": dict}, ...]

        Returns:
            Lista de IDs armazenados
        """
        stored_ids = []

        for file_data in files_data:
            try:
                content = file_data["content"]
                filename = file_data["filename"]
                metadata = file_data.get("metadata", {})

                # Gera embedding do conteúdo
                embeddings = await self.embedding_provider.generate_embeddings([content])
                embedding = embeddings[0]

                # Cria metadados enriquecidos
                enriched_metadata = {
                    **metadata,
                    "filename": filename,
                    "content_type": "uploaded_file",
                    "file_extension": filename.split('.')[-1] if '.' in filename else 'unknown',
                    "stored_at": "manual_upload"
                }

                # Armazena no Qdrant
                point_id = get_qdrant_client().store_embedding(
                    embedding=embedding,
                    metadata=enriched_metadata
                )

                stored_ids.append(point_id)
                logger.info(f"✅ File stored: {filename}")

            except Exception as e:
                logger.error(f"❌ Error storing file {filename}: {e}")
                continue

        logger.info(f"✅ Batch complete: {len(stored_ids)}/{len(files_data)} files stored")
        return stored_ids

    def search_similar_specs(
        self,
        query: str,
        limit: int = 10,
        integration_filter: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Busca especificações similares.

        Args:
            query: Texto da consulta
            limit: Número máximo de resultados
            integration_filter: Filtrar por integração específica

        Returns:
            Resultados da busca
        """
        # Nota: Para busca em tempo real, seria necessário
        # gerar embedding da query primeiro. Esta é uma busca
        # baseada em filtros de metadados.

        filter_conditions = {"content_type": "yaml_spec"}
        if integration_filter:
            filter_conditions["integration_name"] = integration_filter

        # Para busca semântica, seria necessário implementar
        # geração de embedding da query e busca vetorial

        return get_qdrant_client().search_similar(
            query_embedding=[0.0] * self.embedding_provider.get_dimensions(),  # Placeholder
            limit=limit,
            filter_conditions=filter_conditions
        )

    async def store_document(
        self,
        content: str,
        metadata: Dict[str, Any],
        collection_name: str = "documents"
    ) -> str:
        """
        Armazena um documento (chunk) no vector store.

        Args:
            content: Texto do documento/chunk
            metadata: Metadados do documento
            collection_name: Nome da collection (default: "documents")

        Returns:
            ID do ponto armazenado
        """
        try:
            # Verifica tamanho do texto
            token_count = self._count_tokens(content)

            embedding_content = content
            if token_count > MAX_EMBEDDING_TOKENS:
                logger.warning(
                    f"Documento muito grande ({token_count} tokens). Truncando para embedding."
                )
                if self.tokenizer:
                    tokens = self.tokenizer.encode(content)[:MAX_EMBEDDING_TOKENS]
                    embedding_content = self.tokenizer.decode(tokens)
                else:
                    embedding_content = content[:MAX_EMBEDDING_TOKENS * 4]

            # Gera embedding
            embeddings = await self.embedding_provider.generate_embeddings([embedding_content])
            embedding = embeddings[0]

            # Gera hash e ID
            content_hash = hashlib.sha256(content.encode()).hexdigest()
            namespace = uuid.UUID('6ba7b810-9dad-11d1-80b4-00c04fd430c8')
            point_id = str(uuid.uuid5(namespace, content_hash))

            # Enriquece metadados
            enriched_metadata = {
                **metadata,
                "content": content,  # Salva conteúdo completo
                "content_hash": content_hash,
                "content_type": "document",
                "embedding_model": "openai-ada-002",
                "token_count": token_count
            }

            # Armazena no Qdrant
            stored_id = get_qdrant_client().store_embedding(
                embedding=embedding,
                metadata=enriched_metadata,
                point_id=point_id,
                collection_name=collection_name
            )

            return stored_id

        except Exception as e:
            logger.error(f"Erro ao armazenar documento: {e}")
            raise

    async def delete_by_metadata(
        self,
        collection_name: str,
        filter_key: str,
        filter_value: str
    ) -> int:
        """
        Deleta documentos por filtro de metadados.

        Args:
            collection_name: Nome da collection
            filter_key: Chave do filtro
            filter_value: Valor do filtro

        Returns:
            Número de documentos deletados
        """
        try:
            return get_qdrant_client().delete_by_filter(
                collection_name=collection_name,
                filter_key=filter_key,
                filter_value=filter_value
            )
        except Exception as e:
            logger.error(f"Erro ao deletar documentos: {e}")
            raise

    async def search_documents(
        self,
        query: str,
        collection_name: str = "documents",
        limit: int = 10,
        filter_conditions: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Busca documentos similares via busca semântica.

        Args:
            query: Texto da consulta
            collection_name: Nome da collection
            limit: Número máximo de resultados
            filter_conditions: Filtros de metadados

        Returns:
            Lista de documentos similares
        """
        try:
            # Gera embedding da query
            embeddings = await self.embedding_provider.generate_embeddings([query])
            query_embedding = embeddings[0]

            # Busca no Qdrant
            results = get_qdrant_client().search_similar(
                query_embedding=query_embedding,
                limit=limit,
                filter_conditions=filter_conditions,
                collection_name=collection_name
            )

            return results

        except Exception as e:
            logger.error(f"Erro na busca semântica: {e}")
            raise
