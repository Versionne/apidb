"""
Qdrant Vector Database Client

Cliente para interação com o Qdrant Vector Database.
Responsável por armazenar e buscar embeddings de especificações OpenAPI.
"""
import logging
from typing import List, Optional, Dict, Any
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

from app.configs.settings import qdrant_settings

logger = logging.getLogger(__name__)


class QdrantVectorStore:
    """Cliente para Qdrant Vector Database."""

    def __init__(self):
        """Inicializa o cliente Qdrant."""
        self.client = QdrantClient(
            url=qdrant_settings.qdrant_url,
            api_key=qdrant_settings.qdrant_api_key,
        )
        self.collection_name = qdrant_settings.qdrant_collection_name
        self.vector_size = qdrant_settings.qdrant_vector_size
        self.distance_metric = self._get_distance_metric(qdrant_settings.qdrant_distance_metric)

        # A coleção será criada na primeira operação

    def _get_distance_metric(self, metric: str) -> Distance:
        """Converte string de métrica para enum Distance."""
        metric_map = {
            "cosine": Distance.COSINE,
            "euclid": Distance.EUCLID,
            "dot": Distance.DOT,
        }
        return metric_map.get(metric.lower(), Distance.COSINE)

    def _ensure_collection_exists(self):
        """Garante que a coleção existe, criando se necessário."""
        try:
            # Verifica se a coleção já existe
            collections = self.client.get_collections()
            collection_names = [col.name for col in collections.collections]

            if self.collection_name not in collection_names:
                logger.info("Criando coleção '%s' no Qdrant", self.collection_name)
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=self.vector_size,
                        distance=self.distance_metric,
                    ),
                )
                logger.info("Coleção '%s' criada com sucesso", self.collection_name)
            else:
                logger.info("Coleção '%s' já existe", self.collection_name)
        except Exception as e:
            logger.error("Erro ao verificar/criar coleção: %s", e)
            raise

    def _ensure_collection(self, collection_name: str):
        """Garante que uma collection específica existe."""
        try:
            collections = self.client.get_collections()
            collection_names = [col.name for col in collections.collections]

            if collection_name not in collection_names:
                logger.info("Criando coleção '%s' no Qdrant", collection_name)
                self.client.create_collection(
                    collection_name=collection_name,
                    vectors_config=VectorParams(
                        size=self.vector_size,
                        distance=self.distance_metric,
                    ),
                )
                logger.info("Coleção '%s' criada com sucesso", collection_name)
        except Exception as e:
            logger.error("Erro ao criar coleção %s: %s", collection_name, e)
            raise

    def store_embedding(
        self,
        embedding: List[float],
        metadata: Dict[str, Any],
        point_id: Optional[str] = None,
        collection_name: Optional[str] = None
    ) -> str:
        """
        Armazena um embedding no Qdrant.

        Args:
            embedding: Vetor de embedding
            metadata: Metadados associados ao ponto
            point_id: ID opcional do ponto (gerado automaticamente se None)
            collection_name: Nome da collection (usa padrão se None)

        Returns:
            ID do ponto armazenado
        """
        try:
            if point_id is None:
                import uuid
                point_id = str(uuid.uuid4())

            target_collection = collection_name or self.collection_name

            # Garante que a collection existe
            self._ensure_collection(target_collection)

            point = PointStruct(
                id=point_id,
                vector=embedding,
                payload=metadata
            )

            self.client.upsert(
                collection_name=target_collection,
                points=[point]
            )

            logger.info("Embedding armazenado com ID: %s na collection: %s", point_id, target_collection)
            return point_id

        except Exception as e:
            logger.error("Erro ao armazenar embedding: %s", e)
            raise

    def search_similar(
        self,
        query_embedding: List[float],
        limit: int = 10,
        score_threshold: Optional[float] = None,
        filter_conditions: Optional[Dict[str, Any]] = None,
        collection_name: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Busca embeddings similares no Qdrant.

        Args:
            query_embedding: Vetor de consulta
            limit: Número máximo de resultados
            score_threshold: Threshold mínimo de similaridade
            filter_conditions: Dict com chave/valor para filtrar (ex: {"organization_id": "abc123"})
            collection_name: Nome da collection (usa padrão se None)

        Returns:
            Lista de resultados com scores e metadados
        """
        from qdrant_client.models import Filter, FieldCondition, MatchValue

        try:
            target_collection = collection_name or self.collection_name

            # Converte dict de filtros para formato Qdrant Filter
            query_filter = None
            if filter_conditions:
                conditions = []
                for key, value in filter_conditions.items():
                    conditions.append(
                        FieldCondition(
                            key=key,
                            match=MatchValue(value=value)
                        )
                    )
                if conditions:
                    query_filter = Filter(must=conditions)

            search_result = self.client.search(
                collection_name=target_collection,
                query_vector=query_embedding,
                limit=limit,
                score_threshold=score_threshold,
                query_filter=query_filter
            )

            results = []
            for hit in search_result:
                results.append({
                    "id": hit.id,
                    "score": hit.score,
                    "metadata": hit.payload
                })

            logger.info("Busca retornou %d resultados", len(results))
            return results

        except Exception as e:
            logger.error("Erro na busca: %s", e)
            raise

    def delete_points(self, point_ids: List[str], collection_name: Optional[str] = None):
        """
        Remove pontos da coleção.

        Args:
            point_ids: Lista de IDs dos pontos a remover
            collection_name: Nome da collection (usa padrão se None)
        """
        try:
            target_collection = collection_name or self.collection_name
            self.client.delete(
                collection_name=target_collection,
                points_selector=point_ids
            )
            logger.info("Removidos %d pontos da coleção %s", len(point_ids), target_collection)
        except Exception as e:
            logger.error("Erro ao remover pontos: %s", e)
            raise

    def delete_by_filter(
        self,
        collection_name: str,
        filter_key: str,
        filter_value: str
    ) -> int:
        """
        Remove pontos por filtro de metadados.

        Args:
            collection_name: Nome da collection
            filter_key: Chave do filtro nos metadados
            filter_value: Valor do filtro

        Returns:
            Número de pontos deletados
        """
        from qdrant_client.models import Filter, FieldCondition, MatchValue

        try:
            # Primeiro, busca todos os pontos que correspondem ao filtro
            scroll_result = self.client.scroll(
                collection_name=collection_name,
                scroll_filter=Filter(
                    must=[
                        FieldCondition(
                            key=filter_key,
                            match=MatchValue(value=filter_value)
                        )
                    ]
                ),
                limit=1000  # Limite por batch
            )

            points_to_delete = [point.id for point in scroll_result[0]]

            if not points_to_delete:
                logger.info("Nenhum ponto encontrado para deletar")
                return 0

            # Deleta os pontos
            self.client.delete(
                collection_name=collection_name,
                points_selector=points_to_delete
            )

            logger.info("Removidos %d pontos com %s=%s", len(points_to_delete), filter_key, filter_value)
            return len(points_to_delete)

        except Exception as e:
            logger.error("Erro ao deletar por filtro: %s", e)
            raise

    def get_collection_info(self) -> Dict[str, Any]:
        """Retorna informações sobre a coleção."""
        try:
            info = self.client.get_collection(self.collection_name)
            return {
                "name": info.config.name,
                "vector_size": info.config.params.vectors.size,
                "distance_metric": info.config.params.vectors.distance,
                "points_count": info.points_count,
            }
        except Exception as e:
            logger.error("Erro ao obter informações da coleção: %s", e)
            raise


# Instância global será criada quando necessário
_qdrant_client_instance = None

def get_qdrant_client() -> QdrantVectorStore:
    """Factory function para obter instância do cliente Qdrant."""
    global _qdrant_client_instance
    if _qdrant_client_instance is None:
        _qdrant_client_instance = QdrantVectorStore()
    return _qdrant_client_instance
