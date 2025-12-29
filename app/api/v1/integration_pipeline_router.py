"""
Integration Pipeline Router

API endpoints para o pipeline de criação de integrações.
"""

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.integration import (
    IntegrationPipeline,
    IntegrationState,
    PipelineStep,
)
from app.integration.pipeline import (
    create_pipeline,
    get_pipeline,
    delete_pipeline,
)
from app.integration.state import PipelineResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/integration", tags=["Integration Pipeline"])


# ============================================================================
# Request/Response Models
# ============================================================================

class StartIntegrationRequest(BaseModel):
    """Request para iniciar nova integração."""

    display_name: str = Field(..., min_length=2, max_length=100)
    description: str = Field(..., min_length=10, max_length=500)
    logo_url: Optional[str] = None


class ImportDocumentationRequest(BaseModel):
    """Request para importar documentação."""

    source_type: str = Field(..., description="'file' ou 'url'")
    url: Optional[str] = None
    content: Optional[str] = None
    format: Optional[str] = None  # swagger, openapi, html, pdf


class ChatRequest(BaseModel):
    """Request para chat de clarificação."""

    message: str
    field: Optional[str] = None


class ReviewRequest(BaseModel):
    """Request para revisão/edição."""

    action: str = Field(..., description="'view', 'edit' ou 'confirm'")
    yaml_content: Optional[str] = None


class IntegrationStateResponse(BaseModel):
    """Response com estado da integração."""

    session_id: str
    current_step: str
    progress_percentage: float
    display_name: Optional[str] = None
    description: Optional[str] = None
    base_url: Optional[str] = None
    auth_mode: Optional[str] = None
    endpoints_count: int = 0
    yaml_preview: Optional[str] = None


# ============================================================================
# Endpoints
# ============================================================================

@router.post("/start", response_model=PipelineResponse)
async def start_integration(
    request: StartIntegrationRequest,
    user_id: Optional[str] = None,
    organization_id: Optional[str] = None
) -> PipelineResponse:
    """
    Inicia uma nova integração.

    Etapa 1: Identificação (display_name, description, logo)
    """
    logger.info(f"Iniciando integração: {request.display_name}")

    # Criar pipeline
    pipeline = create_pipeline(
        user_id=user_id,
        organization_id=organization_id
    )

    # Processar identificação
    result = await pipeline.process_input({
        "display_name": request.display_name,
        "description": request.description,
        "logo_url": request.logo_url
    })

    return result


@router.post("/{session_id}/import", response_model=PipelineResponse)
async def import_documentation(
    session_id: str,
    request: ImportDocumentationRequest
) -> PipelineResponse:
    """
    Importa documentação da API.

    Etapa 2: Import + Etapa 3: Extração automática
    """
    pipeline = get_pipeline(session_id)

    if not pipeline:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")

    logger.info(f"Importando documentação - Session: {session_id}, Type: {request.source_type}")

    result = await pipeline.process_input({
        "source_type": request.source_type,
        "url": request.url,
        "content": request.content,
        "format": request.format
    })

    return result


@router.post("/{session_id}/upload", response_model=PipelineResponse)
async def upload_documentation(
    session_id: str,
    file: UploadFile = File(...)
) -> PipelineResponse:
    """
    Upload de arquivo de documentação.

    Aceita: PDF, DOCX, MD, YAML, JSON
    """
    pipeline = get_pipeline(session_id)

    if not pipeline:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")

    # Ler conteúdo do arquivo
    content = await file.read()
    content_str = content.decode("utf-8", errors="ignore")

    # Detectar formato
    filename = file.filename.lower() if file.filename else ""
    file_format = None

    if filename.endswith(".json"):
        # Verificar se é Swagger/OpenAPI
        import json
        try:
            data = json.loads(content_str)
            if "swagger" in data or "openapi" in data:
                file_format = "swagger" if "swagger" in data else "openapi"
            else:
                file_format = "json"
        except json.JSONDecodeError:
            file_format = "text"

    elif filename.endswith((".yaml", ".yml")):
        file_format = "yaml"
    elif filename.endswith(".md"):
        file_format = "markdown"
    elif filename.endswith(".pdf"):
        file_format = "pdf"
        # TODO: Implementar parsing de PDF
    elif filename.endswith((".doc", ".docx")):
        file_format = "docx"
        # TODO: Implementar parsing de DOCX

    logger.info(f"Upload - Session: {session_id}, File: {filename}, Format: {file_format}")

    result = await pipeline.process_input({
        "source_type": "file",
        "content": content_str,
        "format": file_format
    })

    return result


@router.post("/{session_id}/chat", response_model=PipelineResponse)
async def chat_clarification(
    session_id: str,
    request: ChatRequest
) -> PipelineResponse:
    """
    Chat para clarificação de campos.

    Etapa 4: Clarificação quando há informações ambíguas.
    """
    pipeline = get_pipeline(session_id)

    if not pipeline:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")

    logger.info(f"Chat - Session: {session_id}, Field: {request.field}")

    result = await pipeline.process_input({
        "message": request.message,
        "field": request.field
    })

    return result


@router.post("/{session_id}/review", response_model=PipelineResponse)
async def review_integration(
    session_id: str,
    request: ReviewRequest
) -> PipelineResponse:
    """
    Revisar e editar integração.

    Etapa 7: Review - permite edição do YAML.
    """
    pipeline = get_pipeline(session_id)

    if not pipeline:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")

    logger.info(f"Review - Session: {session_id}, Action: {request.action}")

    result = await pipeline.process_input({
        "action": request.action,
        "yaml_content": request.yaml_content
    })

    return result


@router.get("/{session_id}/state", response_model=IntegrationStateResponse)
async def get_integration_state(session_id: str) -> IntegrationStateResponse:
    """
    Retorna o estado atual da integração.
    """
    pipeline = get_pipeline(session_id)

    if not pipeline:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")

    state = pipeline.get_state()

    return IntegrationStateResponse(
        session_id=state.session_id,
        current_step=state.current_step,
        progress_percentage=state.get_progress_percentage(),
        display_name=state.display_name.value if state.display_name else None,
        description=state.description.value if state.description else None,
        base_url=state.base_url.value if state.base_url else None,
        auth_mode=state.auth_mode.value if state.auth_mode else None,
        endpoints_count=len(state.endpoints),
        yaml_preview=pipeline.get_yaml()[:1000] if state.yaml_draft else None
    )


@router.get("/{session_id}/yaml")
async def get_yaml(session_id: str) -> Dict[str, Any]:
    """
    Retorna o YAML gerado.
    """
    pipeline = get_pipeline(session_id)

    if not pipeline:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")

    return {
        "session_id": session_id,
        "yaml_content": pipeline.get_yaml(),
        "yaml_dict": pipeline.get_state().yaml_draft
    }


@router.post("/{session_id}/export", response_model=PipelineResponse)
async def export_integration(session_id: str) -> PipelineResponse:
    """
    Exporta a integração final.

    Etapa 8 e 9: Validação e Exportação.
    """
    pipeline = get_pipeline(session_id)

    if not pipeline:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")

    logger.info(f"Exportando integração - Session: {session_id}")

    # Forçar etapa de review/confirm
    pipeline.state.current_step = PipelineStep.REVIEW

    result = await pipeline.process_input({
        "action": "confirm"
    })

    return result


@router.delete("/{session_id}")
async def cancel_integration(session_id: str) -> Dict[str, str]:
    """
    Cancela e remove a integração.
    """
    if delete_pipeline(session_id):
        return {"status": "deleted", "session_id": session_id}
    else:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")


@router.get("/sessions/active")
async def list_active_sessions() -> List[Dict[str, Any]]:
    """
    Lista sessões ativas (para debug/admin).
    """
    from app.integration.pipeline import _pipelines

    sessions = []
    for session_id, pipeline in _pipelines.items():
        state = pipeline.get_state()
        sessions.append({
            "session_id": session_id,
            "current_step": state.current_step,
            "progress": state.get_progress_percentage(),
            "display_name": state.display_name.value if state.display_name else None,
            "created_at": state.started_at.isoformat(),
            "updated_at": state.updated_at.isoformat()
        })

    return sessions
