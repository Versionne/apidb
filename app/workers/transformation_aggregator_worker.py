"""
Transformation Aggregator Worker

Worker Kafka que consome resultados de endpoints processados,
agrega os resultados, gera o YAML final e salva no Qdrant.
"""
import asyncio
import logging
import signal
import sys
import time
from typing import Dict, Any, Optional, List
from datetime import datetime
from collections import defaultdict

from app.configs.settings import kafka_settings, output_settings
from app.kafka.consumer import KafkaConsumerService
from app.kafka.producer import KafkaProducerService, get_kafka_producer
from app.kafka.schemas import (
    EndpointResultMessage,
    TransformationJobMessage,
    TransformationResultMessage,
    MessageStatus
)
from app.services.vector_store_service import VectorStoreService
from app.factories.embedding_factory import EmbeddingFactory
from app.utils.yaml_saver import YAMLSaver
from app.domains.custom_integration_spec import (
    CustomIntegrationSpec,
    AuthConfig,
    AuthMode,
    PaginationConfig,
    IncrementalConfig,
    ResponseConfig,
    EndpointSync,
    PaginationType,
    IncrementalType
)

# Configuração de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class JobState:
    """Estado de um job de transformação em andamento."""
    
    def __init__(self, job_message: TransformationJobMessage):
        self.job_id = job_message.job_id
        self.openapi_spec = job_message.openapi_spec
        self.integration_name = job_message.integration_name
        self.display_name = job_message.display_name
        self.categories = job_message.categories
        self.user_id = job_message.user_id
        self.total_endpoints = job_message.total_endpoints
        
        self.processed_endpoints: Dict[str, Dict[str, Any]] = {}
        self.failed_endpoints: List[Dict[str, Any]] = []
        self.total_processing_time_ms = 0
        
        self.created_at = datetime.utcnow()
        self.last_update = datetime.utcnow()
    
    @property
    def is_complete(self) -> bool:
        """Verifica se todos os endpoints foram processados."""
        return self.successful_count + self.failed_count >= self.total_endpoints
    
    @property
    def successful_count(self) -> int:
        """Número de endpoints processados com sucesso (path + method)."""
        count = 0
        for path, methods in self.processed_endpoints.items():
            count += len(methods)
        return count
    
    @property
    def failed_count(self) -> int:
        """Número de endpoints que falharam."""
        return len(self.failed_endpoints)
    
    def add_result(self, result: EndpointResultMessage) -> None:
        """Adiciona resultado de um endpoint."""
        key = f"{result.path}:{result.method}"
        
        if result.status == MessageStatus.COMPLETED:
            if result.path not in self.processed_endpoints:
                self.processed_endpoints[result.path] = {}
            self.processed_endpoints[result.path][result.method] = result.endpoint_sync_data
        else:
            self.failed_endpoints.append({
                'path': result.path,
                'method': result.method,
                'error': result.error_message
            })
        
        self.total_processing_time_ms += result.processing_time_ms
        self.last_update = datetime.utcnow()


class TransformationAggregatorWorker:
    """
    Worker para agregação de resultados de transformação.
    
    Consome resultados de endpoints do tópico de resultados,
    agrega por job, e quando completo, gera o YAML e salva no Qdrant.
    """
    
    def __init__(self):
        self.consumer_results: Optional[KafkaConsumerService] = None
        self.consumer_jobs: Optional[KafkaConsumerService] = None
        self.producer: Optional[KafkaProducerService] = None
        self.vector_store: Optional[VectorStoreService] = None
        
        self._running = False
        self._jobs: Dict[str, JobState] = {}
        self._jobs_lock = asyncio.Lock()
    
    async def setup(self) -> None:
        """Configura o worker."""
        logger.info("🔧 Configurando Transformation Aggregator Worker...")
        
        # Inicializa Vector Store
        self.vector_store = VectorStoreService(EmbeddingFactory.create())
        logger.info("✅ Vector Store inicializado")
        
        # Inicializa Producer
        self.producer = get_kafka_producer()
        await self.producer.start()
        logger.info("✅ Kafka Producer inicializado")
        
        # Consumer para jobs de transformação
        self.consumer_jobs = KafkaConsumerService(
            topics=[kafka_settings.kafka_topic_transformations],
            group_id=f"{kafka_settings.kafka_consumer_group}-aggregator-jobs"
        )
        self.consumer_jobs.register_handler(
            kafka_settings.kafka_topic_transformations,
            self.handle_transformation_job
        )
        
        # Consumer para resultados de endpoints
        self.consumer_results = KafkaConsumerService(
            topics=[kafka_settings.kafka_topic_results],
            group_id=f"{kafka_settings.kafka_consumer_group}-aggregator-results"
        )
        self.consumer_results.register_handler(
            kafka_settings.kafka_topic_results,
            self.handle_endpoint_result
        )
        
        logger.info("✅ Kafka Consumers configurados")
    
    async def shutdown(self) -> None:
        """Encerra o worker graciosamente."""
        logger.info("🛑 Encerrando worker...")
        self._running = False
        
        if self.consumer_jobs:
            await self.consumer_jobs.stop()
        
        if self.consumer_results:
            await self.consumer_results.stop()
        
        if self.producer:
            await self.producer.stop()
        
        logger.info("✅ Worker encerrado")
    
    async def run(self) -> None:
        """Executa o worker."""
        await self.setup()
        self._running = True
        
        logger.info("=" * 60)
        logger.info("🚀 TRANSFORMATION AGGREGATOR WORKER INICIADO")
        logger.info(f"   Tópico Jobs: {kafka_settings.kafka_topic_transformations}")
        logger.info(f"   Tópico Results: {kafka_settings.kafka_topic_results}")
        logger.info("=" * 60)
        
        try:
            # Executa ambos consumers em paralelo
            await asyncio.gather(
                self.consumer_jobs.consume_forever(concurrency=2),
                self.consumer_results.consume_forever(
                    concurrency=kafka_settings.worker_concurrency
                )
            )
        except asyncio.CancelledError:
            logger.info("🛑 Worker cancelado")
        except Exception as e:
            logger.error(f"❌ Erro no worker: {e}", exc_info=True)
        finally:
            await self.shutdown()
    
    async def handle_transformation_job(self, message_data: Dict[str, Any]) -> None:
        """
        Processa um novo job de transformação.
        
        Args:
            message_data: Dados da mensagem Kafka
        """
        try:
            job = TransformationJobMessage(**message_data)
            
            logger.info(
                f"📥 Novo job de transformação: {job.job_id[:8]}... "
                f"({job.total_endpoints} endpoints)"
            )
            
            async with self._jobs_lock:
                self._jobs[job.job_id] = JobState(job)
            
        except Exception as e:
            logger.error(f"❌ Erro ao processar job: {e}", exc_info=True)
    
    async def handle_endpoint_result(self, message_data: Dict[str, Any]) -> None:
        """
        Processa resultado de um endpoint.
        
        Args:
            message_data: Dados da mensagem Kafka
        """
        try:
            # Ignora mensagens que não são EndpointResultMessage
            # (TransformationResultMessage também vai para este tópico)
            if 'original_message_id' not in message_data or 'path' not in message_data:
                logger.debug("📝 Ignorando mensagem não-endpoint no tópico de results")
                return
            
            result = EndpointResultMessage(**message_data)
            
            logger.info(f"📋 Resultado recebido: {result.method.upper()} {result.path} (job: {result.job_id[:8]}...)")
            
            async with self._jobs_lock:
                job_state = self._jobs.get(result.job_id)
                
                if not job_state:
                    logger.warning(
                        f"⚠️ Job não encontrado: {result.job_id[:8]}... "
                        f"(endpoint: {result.method.upper()} {result.path}) - Jobs ativos: {list(self._jobs.keys())[:3]}"
                    )
                    return
                
                # Adiciona resultado
                job_state.add_result(result)
                
                logger.info(
                    f"📊 Progresso job {result.job_id[:8]}...: "
                    f"{job_state.successful_count + job_state.failed_count}/"
                    f"{job_state.total_endpoints}"
                )
                
                # Verifica se job está completo
                if job_state.is_complete:
                    logger.info(
                        f"✅ Job completo: {result.job_id[:8]}... "
                        f"({job_state.successful_count} ok, "
                        f"{job_state.failed_count} falhas)"
                    )
                    
                    # Finaliza transformação
                    await self._finalize_transformation(job_state)
                    
                    # Remove job da memória
                    del self._jobs[result.job_id]
            
        except Exception as e:
            logger.error(f"❌ Erro ao processar resultado: {e}", exc_info=True)
    
    async def _finalize_transformation(self, job_state: JobState) -> None:
        """
        Finaliza a transformação: gera YAML e salva no Qdrant.
        
        Args:
            job_state: Estado do job completo
        """
        try:
            logger.info(f"🔧 Finalizando transformação: {job_state.job_id[:8]}...")
            
            # Constrói CustomIntegrationSpec
            spec = self._build_integration_spec(job_state)
            
            # Gera YAML
            yaml_content = spec.to_yaml()
            
            # Salva no disco se configurado
            saved_path = None
            if output_settings.save_generated_yamls:
                saver = YAMLSaver(output_dir=output_settings.yaml_output_dir)
                saved_path = saver.save(
                    integration_name=spec.integration_name,
                    yaml_content=yaml_content,
                    add_timestamp=False
                )
                logger.info(f"💾 YAML salvo em: {saved_path}")
            
            # Salva no Qdrant
            qdrant_metadata = {
                "version": job_state.openapi_spec.get('info', {}).get('version', '1.0.0'),
                "title": job_state.display_name or job_state.integration_name,
                "base_url": spec.base_url,
                "auth_mode": spec.auth_config.mode.value,
                "endpoints_count": len(spec.syncs),
                "categories": job_state.categories or []
            }
            
            if job_state.user_id:
                qdrant_metadata["organization_id"] = job_state.user_id
            
            await self.vector_store.store_yaml_spec(
                yaml_content=yaml_content,
                metadata=qdrant_metadata,
                integration_name=spec.integration_name
            )
            
            logger.info(f"🗃️ YAML armazenado no Qdrant: {spec.integration_name}")
            
            # Publica resultado final
            result = TransformationResultMessage(
                job_id=job_state.job_id,
                status=MessageStatus.COMPLETED,
                integration_name=spec.integration_name,
                display_name=spec.display_name,
                categories=job_state.categories,
                processed_endpoints=job_state.processed_endpoints,
                auth_config=spec.auth_config.model_dump() if hasattr(spec.auth_config, 'model_dump') else {},
                rate_limits=spec.request_limits or {},
                base_url=spec.base_url,
                description=spec.description,
                total_endpoints=job_state.total_endpoints,
                successful_endpoints=job_state.successful_count,
                failed_endpoints=job_state.failed_count,
                total_processing_time_ms=job_state.total_processing_time_ms,
                yaml_content=yaml_content,
                saved_to_qdrant=True,
                saved_to_file=saved_path,
                user_id=job_state.user_id,
                completed_at=datetime.utcnow()
            )
            
            await self.producer.send_transformation_result(result)
            
            logger.info(
                f"✅ Transformação finalizada: {spec.integration_name} "
                f"({job_state.total_processing_time_ms}ms total)"
            )
            
        except Exception as e:
            logger.error(f"❌ Erro ao finalizar transformação: {e}", exc_info=True)
            
            # Publica resultado de falha
            result = TransformationResultMessage(
                job_id=job_state.job_id,
                status=MessageStatus.FAILED,
                integration_name=job_state.integration_name or "unknown",
                display_name=job_state.display_name or "Unknown",
                total_endpoints=job_state.total_endpoints,
                successful_endpoints=job_state.successful_count,
                failed_endpoints=job_state.failed_count,
                error_message=str(e),
                completed_at=datetime.utcnow()
            )
            
            await self.producer.send_transformation_result(result)
    
    def _build_integration_spec(self, job_state: JobState) -> CustomIntegrationSpec:
        """
        Constrói CustomIntegrationSpec a partir do estado do job.
        
        Args:
            job_state: Estado do job completo
            
        Returns:
            CustomIntegrationSpec construído
        """
        openapi_spec = job_state.openapi_spec
        
        # Extrai informações básicas
        info = openapi_spec.get('info', {})
        servers = openapi_spec.get('servers', [])
        
        integration_name = job_state.integration_name or info.get('title', 'api').lower().replace(' ', '_')
        display_name = job_state.display_name or info.get('title', 'API')
        description = info.get('description')
        base_url = servers[0].get('url', '') if servers else ''
        
        # Extrai auth config (simplificado - pode ser melhorado)
        auth_config = self._extract_auth_config(openapi_spec)
        
        # Converte endpoints processados
        syncs = {}
        for path, methods in job_state.processed_endpoints.items():
            syncs[path] = {}
            for method, endpoint_data in methods.items():
                if endpoint_data:
                    syncs[path][method] = self._dict_to_endpoint_sync(endpoint_data)
        
        # Componentes normalizados
        components = openapi_spec.get('components')
        
        return CustomIntegrationSpec(
            integration_name=integration_name,
            display_name=display_name,
            description=description,
            categories=job_state.categories or ['integration'],
            auth_config=auth_config,
            base_url=base_url,
            docs_url=openapi_spec.get('externalDocs', {}).get('url'),
            request_limits={'per_second': 10, 'per_minute': 100},
            syncs=syncs,
            components=components
        )
    
    def _extract_auth_config(self, openapi_spec: Dict[str, Any]) -> AuthConfig:
        """Extrai configuração de autenticação do OpenAPI spec."""
        security_schemes = openapi_spec.get('components', {}).get('securitySchemes', {})
        
        if not security_schemes:
            return AuthConfig(mode=AuthMode.NONE)
        
        for name, scheme in security_schemes.items():
            scheme_type = scheme.get('type', '')
            
            if scheme_type == 'oauth2':
                flows = scheme.get('flows', {})
                auth_code = flows.get('authorizationCode', {})
                
                return AuthConfig(
                    mode=AuthMode.OAUTH2,
                    authorization_url=auth_code.get('authorizationUrl'),
                    token_url=auth_code.get('tokenUrl')
                )
            
            elif scheme_type == 'apiKey':
                return AuthConfig(
                    mode=AuthMode.API_KEY,
                    auth_in=scheme.get('in', 'header')
                )
            
            elif scheme_type == 'http' and scheme.get('scheme') == 'bearer':
                return AuthConfig(
                    mode=AuthMode.BEARER,
                    auth_in='header'
                )
        
        return AuthConfig(mode=AuthMode.NONE)
    
    def _dict_to_endpoint_sync(self, data: Dict[str, Any]) -> EndpointSync:
        """Converte dicionário em EndpointSync."""
        # Converte pagination
        pagination_data = data.get("pagination", {})
        pagination = None
        if pagination_data.get("enabled"):
            in_location_str = pagination_data.get("in", "query")
            try:
                in_location = PaginationType[in_location_str.upper()]
            except KeyError:
                in_location = PaginationType.QUERY
                
            pagination = PaginationConfig(
                enabled=True,
                page_param=pagination_data.get("page_param"),
                page_size_param=pagination_data.get("page_size_param"),
                default_page_size=pagination_data.get("default_page_size"),
                in_location=in_location,
                body_key=pagination_data.get("body_key")
            )
        else:
            pagination = PaginationConfig(enabled=False)
        
        # Converte incremental
        incremental_data = data.get("incremental", {})
        incremental = None
        if incremental_data.get("enabled"):
            type_str = incremental_data.get("type", "date_range")
            try:
                inc_type = IncrementalType[type_str.upper()]
            except KeyError:
                inc_type = IncrementalType.DATE_RANGE
            
            in_location_str = incremental_data.get("in", "query")
            try:
                in_location = PaginationType[in_location_str.upper()]
            except KeyError:
                in_location = PaginationType.QUERY
                
            incremental = IncrementalConfig(
                enabled=True,
                type=inc_type,
                date_format=incremental_data.get("date_format"),
                in_location=in_location,
                body_key=incremental_data.get("body_key"),
                start_date_param=incremental_data.get("start_date_param"),
                end_date_param=incremental_data.get("end_date_param"),
                start_date_value=incremental_data.get("start_date_value"),
                end_date_value=incremental_data.get("end_date_value"),
                max_interval_days=incremental_data.get("max_interval_days"),
                cursor_param=incremental_data.get("cursor_param")
            )
        else:
            incremental = IncrementalConfig(enabled=False)
        
        # Converte response config
        response_config = ResponseConfig(
            response_key=data.get("response_key"),
            response_type=data.get("response_type", "object"),
            response_sub_single=data.get("response_sub_single"),
            pk=data.get("pk")
        )
        
        return EndpointSync(
            name=data.get("name", "unknown"),
            summary=data.get("summary"),
            description=data.get("description"),
            additional_body_params=data.get("additional_body_params"),
            pagination=pagination,
            incremental=incremental,
            response_config=response_config,
            schema_properties=data.get("schema_properties"),
            tags=data.get("tags"),
            depends_on=data.get("depends_on"),
            parameters=data.get("parameters")
        )


async def main():
    """Função principal do worker."""
    worker = TransformationAggregatorWorker()
    
    loop = asyncio.get_event_loop()
    
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(
            sig,
            lambda: asyncio.create_task(worker.shutdown())
        )
    
    await worker.run()


if __name__ == "__main__":
    logger.info("🏁 Iniciando Transformation Aggregator Worker...")
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("🛑 Worker interrompido pelo usuário")
    except Exception as e:
        logger.error(f"❌ Erro fatal: {e}", exc_info=True)
        sys.exit(1)

