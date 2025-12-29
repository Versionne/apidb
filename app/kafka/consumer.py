"""
Kafka Consumer Service

Serviço para consumo de mensagens Kafka para processamento
assíncrono de endpoints e transformações OpenAPI.
"""
import json
import logging
from typing import Optional, Callable, Awaitable, Dict, Any, List
import asyncio
from datetime import datetime

from aiokafka import AIOKafkaConsumer
from aiokafka.errors import KafkaError

from app.configs.settings import kafka_settings
from app.kafka.schemas import (
    EndpointProcessingMessage,
    EndpointResultMessage,
    TransformationJobMessage,
    MessageStatus
)

logger = logging.getLogger(__name__)

# Type alias para handlers
MessageHandler = Callable[[Dict[str, Any]], Awaitable[None]]


class KafkaConsumerService:
    """
    Serviço de consumo de mensagens Kafka.
    
    Responsável por consumir mensagens dos tópicos de processamento
    e executar os handlers apropriados.
    """
    
    def __init__(
        self,
        topics: List[str],
        group_id: Optional[str] = None,
        auto_offset_reset: Optional[str] = None
    ):
        """
        Inicializa o consumer.
        
        Args:
            topics: Lista de tópicos para consumir
            group_id: ID do grupo de consumidores
            auto_offset_reset: Onde começar a ler (earliest/latest)
        """
        self.topics = topics
        self.group_id = group_id or kafka_settings.kafka_consumer_group
        self.auto_offset_reset = auto_offset_reset or kafka_settings.kafka_auto_offset_reset
        
        self._consumer: Optional[AIOKafkaConsumer] = None
        self._started = False
        self._handlers: Dict[str, MessageHandler] = {}
        self._running = False
        self._lock = asyncio.Lock()
    
    def register_handler(self, topic: str, handler: MessageHandler) -> None:
        """
        Registra um handler para um tópico específico.
        
        Args:
            topic: Nome do tópico
            handler: Função async para processar mensagens
        """
        self._handlers[topic] = handler
        logger.info(f"📝 Handler registrado para tópico: {topic}")
    
    async def start(self) -> None:
        """Inicializa o consumer Kafka."""
        if self._started:
            return
            
        async with self._lock:
            if self._started:
                return
                
            try:
                self._consumer = AIOKafkaConsumer(
                    *self.topics,
                    bootstrap_servers=kafka_settings.kafka_bootstrap_servers,
                    group_id=self.group_id,
                    auto_offset_reset=self.auto_offset_reset,
                    value_deserializer=lambda m: json.loads(m.decode('utf-8')),
                    key_deserializer=lambda k: k.decode('utf-8') if k else None,
                    enable_auto_commit=True,
                    auto_commit_interval_ms=5000,
                    max_poll_records=kafka_settings.worker_batch_size,
                    session_timeout_ms=30000,
                    heartbeat_interval_ms=10000,
                )
                await self._consumer.start()
                self._started = True
                logger.info(
                    f"✅ Kafka consumer iniciado: {kafka_settings.kafka_bootstrap_servers} "
                    f"(tópicos: {self.topics}, grupo: {self.group_id})"
                )
            except Exception as e:
                logger.error(f"❌ Erro ao iniciar Kafka consumer: {e}")
                raise
    
    async def stop(self) -> None:
        """Encerra o consumer Kafka."""
        self._running = False
        if self._consumer and self._started:
            await self._consumer.stop()
            self._started = False
            logger.info("🛑 Kafka consumer encerrado")
    
    async def consume_forever(
        self,
        concurrency: int = None
    ) -> None:
        """
        Consome mensagens indefinidamente.
        
        Args:
            concurrency: Número de mensagens para processar em paralelo
        """
        await self.start()
        self._running = True
        
        concurrency = concurrency or kafka_settings.worker_concurrency
        semaphore = asyncio.Semaphore(concurrency)
        
        logger.info(f"🚀 Iniciando consumo de mensagens (concorrência: {concurrency})")
        
        try:
            async for message in self._consumer:
                if not self._running:
                    break
                    
                # Processa mensagem com controle de concorrência
                asyncio.create_task(
                    self._process_message_with_semaphore(
                        message, semaphore
                    )
                )
                
        except asyncio.CancelledError:
            logger.info("🛑 Consumo cancelado")
        except Exception as e:
            logger.error(f"❌ Erro no consumo: {e}")
            raise
        finally:
            await self.stop()
    
    async def _process_message_with_semaphore(
        self,
        message,
        semaphore: asyncio.Semaphore
    ) -> None:
        """Processa mensagem com controle de concorrência."""
        async with semaphore:
            await self._process_message(message)
    
    async def _process_message(self, message) -> None:
        """
        Processa uma mensagem individual.
        
        Args:
            message: Mensagem Kafka recebida
        """
        topic = message.topic
        value = message.value
        key = message.key
        
        logger.info(
            f"📥 Mensagem recebida: {topic} "
            f"(key: {key}, partition: {message.partition}, offset: {message.offset})"
        )
        
        handler = self._handlers.get(topic)
        
        if not handler:
            logger.warning(f"⚠️ Nenhum handler para tópico: {topic}")
            return
        
        try:
            start_time = datetime.utcnow()
            logger.info(f"🔧 Executando handler para: {topic}")
            await handler(value)
            processing_time = (datetime.utcnow() - start_time).total_seconds() * 1000
            
            logger.info(
                f"✅ Handler executado: {topic} "
                f"({processing_time:.0f}ms)"
            )
            
        except Exception as e:
            logger.error(
                f"❌ Erro ao processar mensagem: {topic} - {e}",
                exc_info=True
            )
    
    async def consume_batch(
        self,
        timeout_ms: int = None,
        max_records: int = None
    ) -> List[Dict[str, Any]]:
        """
        Consome um batch de mensagens.
        
        Args:
            timeout_ms: Timeout para aguardar mensagens
            max_records: Número máximo de registros
            
        Returns:
            Lista de mensagens consumidas
        """
        await self.start()
        
        timeout_ms = timeout_ms or kafka_settings.worker_batch_timeout_ms
        max_records = max_records or kafka_settings.worker_batch_size
        
        try:
            records = await self._consumer.getmany(
                timeout_ms=timeout_ms,
                max_records=max_records
            )
            
            messages = []
            for tp, msgs in records.items():
                for msg in msgs:
                    messages.append({
                        'topic': msg.topic,
                        'key': msg.key,
                        'value': msg.value,
                        'partition': msg.partition,
                        'offset': msg.offset,
                        'timestamp': msg.timestamp
                    })
            
            if messages:
                logger.debug(f"📥 Batch consumido: {len(messages)} mensagens")
            
            return messages
            
        except KafkaError as e:
            logger.error(f"❌ Erro ao consumir batch: {e}")
            return []


class EndpointConsumer(KafkaConsumerService):
    """
    Consumer especializado para processamento de endpoints.
    
    Consome mensagens do tópico de endpoints e processa cada
    endpoint usando o transformer LLM.
    """
    
    def __init__(self):
        super().__init__(
            topics=[kafka_settings.kafka_topic_endpoints],
            group_id=f"{kafka_settings.kafka_consumer_group}-endpoints"
        )


class TransformationConsumer(KafkaConsumerService):
    """
    Consumer especializado para jobs de transformação.
    
    Consome jobs completos de transformação e coordena
    o processamento de todos os endpoints.
    """
    
    def __init__(self):
        super().__init__(
            topics=[kafka_settings.kafka_topic_transformations],
            group_id=f"{kafka_settings.kafka_consumer_group}-transformations"
        )


class ResultsConsumer(KafkaConsumerService):
    """
    Consumer especializado para resultados de processamento.
    
    Consome resultados de endpoints processados e agrega
    para gerar a transformação final.
    """
    
    def __init__(self):
        super().__init__(
            topics=[kafka_settings.kafka_topic_results],
            group_id=f"{kafka_settings.kafka_consumer_group}-results"
        )

