"""
Async Jobs Router (API v1)

Endpoints para processamento assíncrono via Kafka e
consulta de status de jobs de transformação.
"""
import logging
from typing import Dict, Any, Optional, List
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel, Field

from app.commons.auth import verify_token, TokenData
from app.configs.settings import kafka_settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/async", tags=["Async Processing (Kafka)"])


class AsyncImportRequest(BaseModel):
    """Request para importação assíncrona."""
    openapi_spec: Dict[str, Any] = Field(..., description="Spec OpenAPI completa")
    integration_name: Optional[str] = Field(None, description="Nome da integração")
    display_name: Optional[str] = Field(None, description="Nome de display")
    categories: List[str] = Field(default_factory=list, description="Categorias")
    user_id: Optional[str] = Field(None, description="ID do usuário/organização")


class AsyncJobResponse(BaseModel):
    """Response de um job assíncrono."""
    success: bool
    job_id: str
    status: str
    message: str
    endpoints_count: int
    processing_mode: str = "kafka_async"


class JobStatusResponse(BaseModel):
    """Response de status de um job."""
    job_id: str
    status: str
    progress_percent: float = 0.0
    processed_count: int = 0
    total_count: int = 0
    successful_count: int = 0
    failed_count: int = 0
    message: Optional[str] = None
    yaml_content: Optional[str] = None
    saved_to_qdrant: bool = False


@router.get(
    "/status",
    summary="Kafka Status",
    description="Verifica se o processamento via Kafka está habilitado e disponível."
)
async def get_kafka_status(
    current_user: TokenData = Depends(verify_token)
) -> Dict[str, Any]:
    """Retorna status do Kafka."""
    return {
        "kafka_enabled": kafka_settings.kafka_enabled,
        "bootstrap_servers": kafka_settings.kafka_bootstrap_servers,
        "topics": {
            "endpoints": kafka_settings.kafka_topic_endpoints,
            "results": kafka_settings.kafka_topic_results,
            "transformations": kafka_settings.kafka_topic_transformations
        },
        "consumer_group": kafka_settings.kafka_consumer_group,
        "async_threshold_endpoints": 10
    }


@router.post(
    "/import",
    response_model=AsyncJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Import OpenAPI Async",
    description="""
    Importa e transforma OpenAPI de forma assíncrona via Kafka.
    
    - Cria um job de transformação
    - Envia todos os endpoints para processamento paralelo
    - Retorna job_id para tracking do progresso
    
    Use GET /async/jobs/{job_id} para verificar o status.
    
    Ideal para APIs grandes (>10 endpoints).
    
    Requer autenticação via Bearer token.
    """
)
async def import_async(
    request: AsyncImportRequest,
    current_user: TokenData = Depends(verify_token)
) -> AsyncJobResponse:
    """Importa OpenAPI de forma assíncrona."""
    if not kafka_settings.kafka_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Processamento assíncrono via Kafka não está habilitado"
        )
    
    try:
        from app.services.async_transformation_service import get_async_transformation_service
        
        async_service = get_async_transformation_service()
        
        job_id = await async_service.submit_transformation(
            openapi_spec=request.openapi_spec,
            integration_name=request.integration_name,
            display_name=request.display_name,
            categories=request.categories,
            user_id=request.user_id
        )
        
        # Conta endpoints
        paths = request.openapi_spec.get('paths', {})
        endpoint_count = 0
        for path, methods in paths.items():
            for method in ['get', 'post', 'put', 'patch', 'delete', 'options', 'head']:
                if method in methods:
                    endpoint_count += 1
        
        logger.info(f"✅ Job assíncrono criado: {job_id} ({endpoint_count} endpoints)")
        
        return AsyncJobResponse(
            success=True,
            job_id=job_id,
            status="processing",
            message=f"Job iniciado. {endpoint_count} endpoints serão processados.",
            endpoints_count=endpoint_count
        )
        
    except Exception as e:
        logger.error(f"❌ Erro ao criar job assíncrono: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao criar job: {str(e)}"
        )


@router.get(
    "/jobs/{job_id}",
    response_model=JobStatusResponse,
    summary="Get Job Status",
    description="""
    Consulta o status de um job de transformação assíncrona.
    
    Possíveis status:
    - pending: Job criado, aguardando processamento
    - processing: Endpoints sendo processados
    - completed: Transformação concluída com sucesso
    - failed: Falha no processamento
    
    Quando completed, o campo yaml_content contém o YAML gerado.
    """
)
async def get_job_status(
    job_id: str,
    current_user: TokenData = Depends(verify_token)
) -> JobStatusResponse:
    """Consulta status de um job."""
    # TODO: Implementar consulta de status do job
    # Por enquanto, retorna status placeholder
    # Em produção, isso seria consultado do Redis/banco de dados
    
    return JobStatusResponse(
        job_id=job_id,
        status="processing",
        progress_percent=0.0,
        processed_count=0,
        total_count=0,
        message="Status tracking em desenvolvimento. Aguarde o resultado no Qdrant."
    )


@router.delete(
    "/jobs/{job_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Cancel Job",
    description="Cancela um job de transformação em andamento."
)
async def cancel_job(
    job_id: str,
    current_user: TokenData = Depends(verify_token)
) -> None:
    """Cancela um job em andamento."""
    # TODO: Implementar cancelamento de job
    logger.info(f"🛑 Cancelamento solicitado para job: {job_id}")
    # Por enquanto, apenas loga a solicitação

