"""
Kafka Producer Service

Serviço para produção de mensagens Kafka para processamento
assíncrono de transformações OpenAPI.
"""
import json
import logging
from typing import Optional, Dict, Any, List
from functools import lru_cache
import asyncio

from aiokafka import AIOKafkaProducer
from aiokafka.errors import KafkaError

from app.configs.settings import kafka_settings
from app.kafka.schemas import (
    EndpointProcessingMessage,
    TransformationJobMessage,
    TransformationResultMessage,
    MessageStatus
)

logger = logging.getLogger(__name__)


class KafkaProducerService:
    """
    Serviço de produção de mensagens Kafka.
    
    Responsável por enviar mensagens para os tópicos de processamento
    de endpoints e transformações.
    """
    
    def __init__(self):
        self._producer: Optional[AIOKafkaProducer] = None
        self._started = False
        self._lock = asyncio.Lock()
    
    async def start(self) -> None:
        """Inicializa o producer Kafka."""
        if self._started:
            return
            
        async with self._lock:
            if self._started:
                return
                
            try:
                self._producer = AIOKafkaProducer(
                    bootstrap_servers=kafka_settings.kafka_bootstrap_servers,
                    value_serializer=lambda v: json.dumps(v, default=str).encode('utf-8'),
                    key_serializer=lambda k: k.encode('utf-8') if k else None,
                    acks=kafka_settings.kafka_producer_acks,
                    compression_type='gzip',
                    max_request_size=10485760,  # 10MB
                    request_timeout_ms=30000,
                )
                await self._producer.start()
                self._started = True
                logger.info(f"✅ Kafka producer iniciado: {kafka_settings.kafka_bootstrap_servers}")
            except Exception as e:
                logger.error(f"❌ Erro ao iniciar Kafka producer: {e}")
                raise
    
    async def stop(self) -> None:
        """Encerra o producer Kafka."""
        if self._producer and self._started:
            await self._producer.stop()
            self._started = False
            logger.info("🛑 Kafka producer encerrado")
    
    async def _ensure_started(self) -> None:
        """Garante que o producer está iniciado."""
        if not self._started:
            await self.start()
    
    async def send_endpoint_for_processing(
        self,
        message: EndpointProcessingMessage
    ) -> bool:
        """
        Envia um endpoint para processamento.
        
        Args:
            message: Mensagem com dados do endpoint
            
        Returns:
            True se enviado com sucesso
        """
        await self._ensure_started()
        
        try:
            # Usa job_id + path como key para particionamento
            key = f"{message.job_id}:{message.path}:{message.method}"
            
            await self._producer.send_and_wait(
                topic=kafka_settings.kafka_topic_endpoints,
                value=message.model_dump(),
                key=key
            )
            
            logger.debug(
                f"📤 Endpoint enviado para processamento: "
                f"{message.method.upper()} {message.path} (job: {message.job_id[:8]}...)"
            )
            return True
            
        except KafkaError as e:
            logger.error(f"❌ Erro ao enviar endpoint para Kafka: {e}")
            return False
    
    async def send_endpoints_batch(
        self,
        messages: List[EndpointProcessingMessage]
    ) -> int:
        """
        Envia múltiplos endpoints em batch.
        
        Args:
            messages: Lista de mensagens de endpoints
            
        Returns:
            Número de mensagens enviadas com sucesso
        """
        await self._ensure_started()
        
        success_count = 0
        batch = self._producer.create_batch()
        
        for message in messages:
            key = f"{message.job_id}:{message.path}:{message.method}"
            
            try:
                # Serializa valor
                value = json.dumps(message.model_dump(), default=str).encode('utf-8')
                key_bytes = key.encode('utf-8')
                
                # Adiciona ao batch
                metadata = batch.append(
                    key=key_bytes,
                    value=value,
                    timestamp=None
                )
                
                if metadata is None:
                    # Batch cheio, envia e cria novo
                    partitions = await self._producer.partitions_for(
                        kafka_settings.kafka_topic_endpoints
                    )
                    partition = hash(key) % len(partitions)
                    
                    await self._producer.send_batch(
                        batch,
                        kafka_settings.kafka_topic_endpoints,
                        partition=partition
                    )
                    batch = self._producer.create_batch()
                    
                    # Re-adiciona a mensagem atual
                    batch.append(key=key_bytes, value=value, timestamp=None)
                
                success_count += 1
                
            except Exception as e:
                logger.error(f"❌ Erro ao adicionar mensagem ao batch: {e}")
        
        # Envia batch final se houver mensagens
        if batch.record_count() > 0:
            try:
                partitions = await self._producer.partitions_for(
                    kafka_settings.kafka_topic_endpoints
                )
                partition = 0 if not messages else hash(messages[0].job_id) % len(partitions)
                
                await self._producer.send_batch(
                    batch,
                    kafka_settings.kafka_topic_endpoints,
                    partition=partition
                )
            except Exception as e:
                logger.error(f"❌ Erro ao enviar batch final: {e}")
        
        logger.info(f"📤 Batch enviado: {success_count}/{len(messages)} mensagens")
        return success_count
    
    async def send_transformation_job(
        self,
        message: TransformationJobMessage
    ) -> bool:
        """
        Envia um job de transformação completo.
        
        Args:
            message: Mensagem do job de transformação
            
        Returns:
            True se enviado com sucesso
        """
        await self._ensure_started()
        
        try:
            await self._producer.send_and_wait(
                topic=kafka_settings.kafka_topic_transformations,
                value=message.model_dump(),
                key=message.job_id
            )
            
            logger.info(
                f"📤 Job de transformação enviado: {message.job_id} "
                f"({message.total_endpoints} endpoints)"
            )
            return True
            
        except KafkaError as e:
            logger.error(f"❌ Erro ao enviar job de transformação: {e}")
            return False
    
    async def send_endpoint_result(
        self,
        job_id: str,
        path: str,
        method: str,
        result_data: Dict[str, Any],
        original_message_id: str,
        status: MessageStatus = MessageStatus.COMPLETED,
        processing_time_ms: int = 0,
        error_message: Optional[str] = None
    ) -> bool:
        """
        Envia resultado de processamento de endpoint.
        
        Args:
            job_id: ID do job pai
            path: Path do endpoint
            method: Método HTTP
            result_data: Dados do EndpointSync
            original_message_id: ID da mensagem original
            status: Status do processamento
            processing_time_ms: Tempo de processamento
            error_message: Mensagem de erro se houver
            
        Returns:
            True se enviado com sucesso
        """
        await self._ensure_started()
        
        from app.kafka.schemas import EndpointResultMessage
        
        message = EndpointResultMessage(
            original_message_id=original_message_id,
            job_id=job_id,
            path=path,
            method=method,
            status=status,
            endpoint_sync_data=result_data,
            processing_time_ms=processing_time_ms,
            error_message=error_message
        )
        
        try:
            key = f"{job_id}:{path}:{method}"
            
            await self._producer.send_and_wait(
                topic=kafka_settings.kafka_topic_results,
                value=message.model_dump(),
                key=key
            )
            
            logger.info(
                f"📤 Resultado enviado: {method.upper()} {path} "
                f"(job: {job_id[:8]}..., status: {status.value}, {processing_time_ms}ms)"
            )
            return True
            
        except KafkaError as e:
            logger.error(f"❌ Erro ao enviar resultado: {e}")
            return False
        except Exception as e:
            logger.error(f"❌ Erro inesperado ao enviar resultado: {e}", exc_info=True)
            return False
    
    async def send_transformation_result(
        self,
        result: TransformationResultMessage
    ) -> bool:
        """
        Envia resultado completo de transformação.
        
        Args:
            result: Mensagem com resultado da transformação
            
        Returns:
            True se enviado com sucesso
        """
        await self._ensure_started()
        
        try:
            await self._producer.send_and_wait(
                topic=kafka_settings.kafka_topic_results,
                value=result.model_dump(),
                key=result.job_id
            )
            
            logger.info(
                f"📤 Resultado de transformação enviado: {result.job_id} "
                f"(status: {result.status.value})"
            )
            return True
            
        except KafkaError as e:
            logger.error(f"❌ Erro ao enviar resultado de transformação: {e}")
            return False


# Singleton instance
_producer_instance: Optional[KafkaProducerService] = None


@lru_cache(maxsize=1)
def get_kafka_producer() -> KafkaProducerService:
    """Retorna instância singleton do Kafka producer."""
    global _producer_instance
    if _producer_instance is None:
        _producer_instance = KafkaProducerService()
    return _producer_instance


async def init_kafka_producer() -> KafkaProducerService:
    """Inicializa e retorna o Kafka producer."""
    producer = get_kafka_producer()
    await producer.start()
    return producer


async def shutdown_kafka_producer() -> None:
    """Encerra o Kafka producer."""
    producer = get_kafka_producer()
    await producer.stop()

