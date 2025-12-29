"""
Async Transformation Service

Serviço para orquestração de transformações assíncronas via Kafka.
Substitui o processamento síncrono quando Kafka está habilitado.
"""
import logging
import uuid
from typing import Dict, Any, List, Optional
from datetime import datetime

from app.configs.settings import kafka_settings
from app.kafka.producer import get_kafka_producer
from app.kafka.schemas import (
    EndpointProcessingMessage,
    TransformationJobMessage,
    MessageStatus
)
from app.domains.transformation_context import TransformationContext
from app.domains.openapi_spec import OpenAPISpec

logger = logging.getLogger(__name__)


class AsyncTransformationService:
    """
    Serviço para transformações assíncronas via Kafka.
    
    Responsável por:
    - Criar jobs de transformação
    - Enviar endpoints para processamento
    - Coordenar o fluxo de mensagens Kafka
    """
    
    def __init__(self):
        self._producer = None
    
    async def _ensure_producer(self):
        """Garante que o producer está inicializado."""
        if self._producer is None:
            self._producer = get_kafka_producer()
            await self._producer.start()
    
    async def submit_transformation(
        self,
        openapi_spec: Dict[str, Any],
        integration_name: Optional[str] = None,
        display_name: Optional[str] = None,
        categories: List[str] = None,
        user_id: Optional[str] = None,
        target_endpoints: List[str] = None
    ) -> str:
        """
        Submete uma transformação para processamento assíncrono.
        
        Args:
            openapi_spec: Spec OpenAPI completa
            integration_name: Nome da integração
            display_name: Nome de exibição
            categories: Lista de categorias
            user_id: ID do usuário/organização
            target_endpoints: Endpoints específicos (ou todos se None)
            
        Returns:
            job_id: ID do job criado para tracking
        """
        await self._ensure_producer()
        
        # Gera job_id
        job_id = str(uuid.uuid4())
        
        # Extrai paths do OpenAPI
        paths = openapi_spec.get('paths', {})
        paths_to_process = target_endpoints or list(paths.keys())
        
        # Conta total de endpoints (considerando métodos HTTP)
        total_endpoints = 0
        for path in paths_to_process:
            methods = paths.get(path, {})
            for method in ['get', 'post', 'put', 'patch', 'delete', 'options', 'head']:
                if method in methods:
                    total_endpoints += 1
        
        logger.info(
            f"📋 Criando job de transformação assíncrona: {job_id[:8]}... "
            f"({total_endpoints} endpoints)"
        )
        
        # Cria mensagem do job
        job_message = TransformationJobMessage(
            job_id=job_id,
            openapi_spec=openapi_spec,
            integration_name=integration_name,
            display_name=display_name,
            categories=categories or [],
            user_id=user_id,
            target_endpoints=paths_to_process,
            total_endpoints=total_endpoints,
            status=MessageStatus.PENDING
        )
        
        # Envia job para tópico de transformações
        await self._producer.send_transformation_job(job_message)
        
        # Prepara contexto serializado para as mensagens de endpoint
        context_data = {
            'openapi_spec': openapi_spec,
            'integration_name': integration_name,
            'display_name': display_name,
            'categories': categories or []
        }
        
        # Envia cada endpoint para processamento
        messages = []
        for path in paths_to_process:
            methods_data = paths.get(path, {})
            
            for method in ['get', 'post', 'put', 'patch', 'delete', 'options', 'head']:
                if method not in methods_data:
                    continue
                
                operation = methods_data[method]
                
                message = EndpointProcessingMessage(
                    job_id=job_id,
                    path=path,
                    method=method,
                    operation=operation,
                    context_data=context_data,
                    priority=5  # Prioridade normal
                )
                
                messages.append(message)
        
        # Envia todos os endpoints em batch
        success_count = await self._producer.send_endpoints_batch(messages)
        
        logger.info(
            f"✅ Job {job_id[:8]}... criado: "
            f"{success_count}/{len(messages)} endpoints enviados para processamento"
        )
        
        return job_id
    
    async def submit_single_endpoint(
        self,
        job_id: str,
        path: str,
        method: str,
        operation: Dict[str, Any],
        context_data: Dict[str, Any] = None,
        priority: int = 5
    ) -> str:
        """
        Submete um único endpoint para processamento.
        
        Args:
            job_id: ID do job pai
            path: Path do endpoint
            method: Método HTTP
            operation: Spec da operação
            context_data: Dados de contexto
            priority: Prioridade (1=alta, 10=baixa)
            
        Returns:
            message_id: ID da mensagem criada
        """
        await self._ensure_producer()
        
        message = EndpointProcessingMessage(
            job_id=job_id,
            path=path,
            method=method,
            operation=operation,
            context_data=context_data or {},
            priority=priority
        )
        
        success = await self._producer.send_endpoint_for_processing(message)
        
        if success:
            logger.debug(
                f"📤 Endpoint enviado: {method.upper()} {path} "
                f"(job: {job_id[:8]}...)"
            )
        
        return message.message_id if success else None
    
    async def resubmit_failed_endpoints(
        self,
        job_id: str,
        failed_endpoints: List[Dict[str, Any]],
        context_data: Dict[str, Any] = None
    ) -> int:
        """
        Reenvia endpoints que falharam.
        
        Args:
            job_id: ID do job
            failed_endpoints: Lista de endpoints que falharam
            context_data: Dados de contexto
            
        Returns:
            Número de endpoints reenviados
        """
        await self._ensure_producer()
        
        messages = []
        for endpoint in failed_endpoints:
            message = EndpointProcessingMessage(
                job_id=job_id,
                path=endpoint['path'],
                method=endpoint['method'],
                operation=endpoint.get('operation', {}),
                context_data=context_data or {},
                retry_count=endpoint.get('retry_count', 0) + 1,
                priority=3  # Prioridade mais alta para retries
            )
            messages.append(message)
        
        success_count = await self._producer.send_endpoints_batch(messages)
        
        logger.info(
            f"🔄 {success_count} endpoints reenviados para job {job_id[:8]}..."
        )
        
        return success_count


# Singleton instance
_async_service: Optional[AsyncTransformationService] = None


def get_async_transformation_service() -> AsyncTransformationService:
    """Retorna instância singleton do serviço."""
    global _async_service
    if _async_service is None:
        _async_service = AsyncTransformationService()
    return _async_service

