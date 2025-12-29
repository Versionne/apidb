"""
Endpoint Processor Worker

Worker Kafka que consome mensagens de endpoints para processamento
e envia os resultados de volta. Responsável pela análise semântica
de cada endpoint usando LLM.
"""
import asyncio
import logging
import signal
import sys
import time
from typing import Dict, Any, Optional
from datetime import datetime

from app.configs.settings import kafka_settings, llm_generation_settings
from app.kafka.consumer import KafkaConsumerService
from app.kafka.producer import KafkaProducerService, get_kafka_producer
from app.kafka.schemas import (
    EndpointProcessingMessage,
    EndpointResultMessage,
    MessageStatus
)
from app.factories.llm_factory import LLMFactory
from app.interfaces.llm_provider import LLMMessage
from app.utils.prompt_loader import format_prompt, load_prompt
from app.domains.transformation_context import TransformationContext

# Configuração de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class EndpointProcessorWorker:
    """
    Worker para processamento de endpoints via Kafka.
    
    Consome mensagens do tópico de endpoints, processa cada endpoint
    usando LLM e envia os resultados para o tópico de resultados.
    """
    
    def __init__(self):
        self.consumer: Optional[KafkaConsumerService] = None
        self.producer: Optional[KafkaProducerService] = None
        self.llm = None
        self._running = False
        self._shutdown_event = asyncio.Event()
        
        # Configurações de processamento
        self.temperature = llm_generation_settings.llm_analysis_temperature
        self.max_tokens = llm_generation_settings.llm_max_tokens
        self.max_retries = 3
    
    async def setup(self) -> None:
        """Configura o worker."""
        logger.info("🔧 Configurando Endpoint Processor Worker...")
        
        # Inicializa LLM
        self.llm = LLMFactory.create()
        logger.info(f"✅ LLM inicializado")
        
        # Inicializa Producer
        self.producer = get_kafka_producer()
        await self.producer.start()
        logger.info("✅ Kafka Producer inicializado")
        
        # Inicializa Consumer
        self.consumer = KafkaConsumerService(
            topics=[kafka_settings.kafka_topic_endpoints],
            group_id=f"{kafka_settings.kafka_consumer_group}-endpoint-processor"
        )
        
        # Registra handler
        self.consumer.register_handler(
            kafka_settings.kafka_topic_endpoints,
            self.process_endpoint_message
        )
        
        logger.info("✅ Kafka Consumer configurado")
    
    async def shutdown(self) -> None:
        """Encerra o worker graciosamente."""
        logger.info("🛑 Encerrando worker...")
        self._running = False
        self._shutdown_event.set()
        
        if self.consumer:
            await self.consumer.stop()
        
        if self.producer:
            await self.producer.stop()
        
        logger.info("✅ Worker encerrado")
    
    async def run(self) -> None:
        """Executa o worker."""
        await self.setup()
        self._running = True
        
        logger.info("=" * 60)
        logger.info("🚀 ENDPOINT PROCESSOR WORKER INICIADO")
        logger.info(f"   Tópico: {kafka_settings.kafka_topic_endpoints}")
        logger.info(f"   Grupo: {kafka_settings.kafka_consumer_group}-endpoint-processor")
        logger.info(f"   Concorrência: {kafka_settings.worker_concurrency}")
        logger.info("=" * 60)
        
        try:
            await self.consumer.consume_forever(
                concurrency=kafka_settings.worker_concurrency
            )
        except asyncio.CancelledError:
            logger.info("🛑 Worker cancelado")
        except Exception as e:
            logger.error(f"❌ Erro no worker: {e}", exc_info=True)
        finally:
            await self.shutdown()
    
    async def process_endpoint_message(self, message_data: Dict[str, Any]) -> None:
        """
        Processa uma mensagem de endpoint.
        
        Args:
            message_data: Dados da mensagem Kafka deserializados
        """
        start_time = time.time()
        
        try:
            # Parseia mensagem
            message = EndpointProcessingMessage(**message_data)
            
            logger.info(
                f"📥 Processando: {message.method.upper()} {message.path} "
                f"(job: {message.job_id[:8]}...)"
            )
            
            # Processa endpoint
            result_data = await self._process_endpoint(
                path=message.path,
                method=message.method,
                operation=message.operation,
                context_data=message.context_data
            )
            
            processing_time_ms = int((time.time() - start_time) * 1000)
            
            # Envia resultado
            await self.producer.send_endpoint_result(
                job_id=message.job_id,
                path=message.path,
                method=message.method,
                result_data=result_data,
                original_message_id=message.message_id,
                status=MessageStatus.COMPLETED,
                processing_time_ms=processing_time_ms
            )
            
            logger.info(
                f"✅ Concluído: {message.method.upper()} {message.path} "
                f"({processing_time_ms}ms)"
            )
            
        except Exception as e:
            processing_time_ms = int((time.time() - start_time) * 1000)
            error_msg = str(e)
            
            logger.error(
                f"❌ Erro ao processar endpoint: {error_msg}",
                exc_info=True
            )
            
            # Verifica se deve retentar
            message = EndpointProcessingMessage(**message_data)
            
            if message.retry_count < message.max_retries:
                # Reenvia para retry
                message.retry_count += 1
                await self.producer.send_endpoint_for_processing(message)
                logger.info(
                    f"🔄 Reenviado para retry: {message.method.upper()} {message.path} "
                    f"(tentativa {message.retry_count}/{message.max_retries})"
                )
            else:
                # Envia resultado de falha
                await self.producer.send_endpoint_result(
                    job_id=message.job_id,
                    path=message.path,
                    method=message.method,
                    result_data=self._basic_endpoint_analysis(
                        message.path,
                        message.method,
                        message.operation
                    ),
                    original_message_id=message.message_id,
                    status=MessageStatus.FAILED,
                    processing_time_ms=processing_time_ms,
                    error_message=error_msg
                )
    
    async def _process_endpoint(
        self,
        path: str,
        method: str,
        operation: Dict[str, Any],
        context_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Processa um endpoint usando LLM.
        
        Args:
            path: Path do endpoint
            method: Método HTTP
            operation: Spec da operação OpenAPI
            context_data: Dados de contexto serializados
            
        Returns:
            Dados do endpoint processado
        """
        import json
        
        # Carrega prompts
        system_prompt = load_prompt("system_prompt")
        
        # Resolve refs se houver context com OpenAPI spec
        resolved_operation = operation
        if context_data and 'openapi_spec' in context_data:
            context = TransformationContext(
                openapi_spec=context_data['openapi_spec'],
                integration_name=context_data.get('integration_name'),
                display_name=context_data.get('display_name'),
                categories=context_data.get('categories', [])
            )
            resolved_operation = self._resolve_refs(operation, context)
        
        user_prompt = format_prompt(
            "analyze_endpoint",
            method=method.upper(),
            path=path,
            spec=json.dumps(resolved_operation, indent=2, ensure_ascii=False)
        )
        
        messages = [
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=user_prompt)
        ]
        
        # Chama LLM
        result = await self.llm.generate_json(
            messages,
            temperature=self.temperature,
            max_tokens=self.max_tokens
        )
        
        return result
    
    def _resolve_refs(
        self,
        data: Any,
        context: TransformationContext,
        depth: int = 0,
        max_depth: int = 10
    ) -> Any:
        """
        Resolve recursivamente todas as referências $ref.
        
        Args:
            data: Dados a serem resolvidos
            context: Contexto com o OpenAPI spec
            depth: Profundidade atual
            max_depth: Profundidade máxima
            
        Returns:
            Dados com refs resolvidas
        """
        if depth > max_depth:
            return data
            
        if isinstance(data, dict):
            if "$ref" in data:
                ref = data["$ref"]
                resolved = context.get_schema(ref)
                if resolved:
                    return self._resolve_refs(resolved, context, depth + 1, max_depth)
                return data
            
            return {k: self._resolve_refs(v, context, depth + 1, max_depth) for k, v in data.items()}
            
        elif isinstance(data, list):
            return [self._resolve_refs(item, context, depth + 1, max_depth) for item in data]
        
        return data
    
    def _basic_endpoint_analysis(
        self,
        path: str,
        method: str,
        operation: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Análise básica sem LLM (fallback)."""
        return {
            "name": path.replace("/", "_").strip("_"),
            "summary": operation.get("summary", ""),
            "description": operation.get("description", ""),
            "pagination": {"enabled": False},
            "incremental": {"enabled": False},
            "response_key": None,
            "response_type": "object",
            "pk": [],
            "tags": operation.get("tags", [])
        }


def setup_signal_handlers(worker: EndpointProcessorWorker) -> None:
    """Configura handlers de sinais para shutdown gracioso."""
    loop = asyncio.get_event_loop()
    
    def signal_handler(sig):
        logger.info(f"📡 Sinal recebido: {sig}")
        asyncio.create_task(worker.shutdown())
    
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, lambda s=sig: signal_handler(s))


async def main():
    """Função principal do worker."""
    worker = EndpointProcessorWorker()
    
    # Setup signal handlers
    loop = asyncio.get_event_loop()
    
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(
            sig,
            lambda: asyncio.create_task(worker.shutdown())
        )
    
    await worker.run()


if __name__ == "__main__":
    logger.info("🏁 Iniciando Endpoint Processor Worker...")
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("🛑 Worker interrompido pelo usuário")
    except Exception as e:
        logger.error(f"❌ Erro fatal: {e}", exc_info=True)
        sys.exit(1)

