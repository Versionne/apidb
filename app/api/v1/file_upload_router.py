"""
File Upload Router (API v1) - Entrega 4

Endpoints para upload e processamento de documentos multi-formato.
Integra com os parsers e o sistema RAG (Qdrant).
"""

import logging
import uuid
from typing import Dict, Any, Optional, List
from pathlib import Path
from datetime import datetime

from fastapi import APIRouter, HTTPException, UploadFile, File, Form, status, Depends
from pydantic import BaseModel

from app.services.file_parsers import ParserFactory, get_parser_for_file, ParsedDocument
from app.services.vector_store_service import VectorStoreService
from app.factories.embedding_factory import EmbeddingFactory
from app.commons.auth import verify_token, TokenData

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/files", tags=["File Upload"])

# Instância do serviço de vector store
vector_store_service = VectorStoreService(EmbeddingFactory.create())


# ============== Schemas ==============

class FileUploadResponse(BaseModel):
    """Resposta do upload de arquivo"""
    success: bool
    file_id: str
    file_name: str
    file_type: str
    file_size: int
    chunks_indexed: int
    total_chars: int
    total_words: int
    message: str


class FileListResponse(BaseModel):
    """Resposta da listagem de arquivos"""
    files: List[Dict[str, Any]]
    total: int


class SupportedFormatsResponse(BaseModel):
    """Resposta com formatos suportados"""
    extensions: List[str]
    mime_types: List[str]


# ============== Endpoints ==============

@router.get(
    "/supported-formats",
    response_model=SupportedFormatsResponse,
    summary="Lista formatos suportados",
    description="Retorna a lista de extensões e MIME types suportados para upload."
)
async def get_supported_formats() -> SupportedFormatsResponse:
    """Lista todos os formatos de arquivo suportados"""
    return SupportedFormatsResponse(
        extensions=ParserFactory.get_supported_extensions(),
        mime_types=ParserFactory.get_supported_mime_types()
    )


@router.post(
    "/upload",
    response_model=FileUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload e processa documento",
    description="""
    Faz upload de um documento, extrai o texto e indexa no sistema RAG.

    **Formatos suportados:**
    - Texto: `.txt`, `.md`, `.log`
    - PDF: `.pdf`
    - Word: `.docx`
    - PowerPoint: `.pptx`
    - Planilhas: `.csv`, `.xlsx`, `.xls`

    **Processo:**
    1. Upload do arquivo
    2. Extração de texto (via parser apropriado)
    3. Divisão em chunks
    4. Geração de embeddings
    5. Indexação no Qdrant

    Requer autenticação via Bearer token.
    """
)
async def upload_and_process_file(
    file: UploadFile = File(..., description="Arquivo para processar"),
    organization_id: Optional[str] = Form(None, description="ID da organização"),
    project_id: Optional[str] = Form(None, description="ID do projeto"),
    tags: Optional[str] = Form(None, description="Tags separadas por vírgula"),
    current_user: TokenData = Depends(verify_token)
) -> FileUploadResponse:
    """
    Upload de arquivo com extração de texto e indexação no RAG.
    """
    try:
        # Validar arquivo
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Nome do arquivo não fornecido"
            )

        file_path = Path(file.filename)

        # Verificar se o formato é suportado
        if not ParserFactory.is_supported(file_path=file_path, mime_type=file.content_type):
            supported = ParserFactory.get_supported_extensions()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Formato não suportado. Formatos aceitos: {', '.join(supported)}"
            )

        # Ler conteúdo do arquivo
        file_content = await file.read()
        file_size = len(file_content)

        # Limite de 50MB
        max_size = 50 * 1024 * 1024
        if file_size > max_size:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Arquivo muito grande. Máximo permitido: 50MB"
            )

        # Processar arquivo com o parser apropriado
        parsed_doc = await get_parser_for_file(
            file_path=file_path,
            file_content=file_content,
            mime_type=file.content_type
        )

        if parsed_doc is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Não foi possível processar o arquivo"
            )

        if not parsed_doc.success:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Erro ao extrair texto: {parsed_doc.error_message}"
            )

        # Gerar ID único para o arquivo
        file_id = str(uuid.uuid4())

        # Preparar metadados
        metadata = {
            "file_id": file_id,
            "file_name": file.filename,
            "file_type": file.content_type or parsed_doc.file_type,
            "file_size": file_size,
            "content_hash": parsed_doc.content_hash,
            "uploaded_by": current_user.sub if current_user else "anonymous",
            "uploaded_at": datetime.utcnow().isoformat(),
            "total_pages": parsed_doc.total_pages,
            "total_chars": parsed_doc.total_chars,
            "total_words": parsed_doc.total_words,
            **parsed_doc.metadata
        }

        if organization_id:
            metadata["organization_id"] = organization_id
        if project_id:
            metadata["project_id"] = project_id
        if tags:
            metadata["tags"] = [t.strip() for t in tags.split(",")]

        # Indexar chunks no Qdrant
        indexed_count = 0
        for chunk in parsed_doc.chunks:
            try:
                chunk_metadata = {
                    **metadata,
                    "chunk_index": chunk.chunk_index,
                    "page_number": chunk.page_number,
                    "section_title": chunk.section_title,
                    **chunk.metadata
                }

                # Gerar embedding e armazenar
                await vector_store_service.store_document(
                    content=chunk.content,
                    metadata=chunk_metadata,
                    collection_name="documents"
                )
                indexed_count += 1

            except Exception as e:
                logger.warning(f"Erro ao indexar chunk {chunk.chunk_index}: {e}")

        logger.info(
            f"Arquivo processado: {file.filename} - "
            f"{indexed_count}/{len(parsed_doc.chunks)} chunks indexados"
        )

        return FileUploadResponse(
            success=True,
            file_id=file_id,
            file_name=file.filename,
            file_type=file.content_type or parsed_doc.file_type,
            file_size=file_size,
            chunks_indexed=indexed_count,
            total_chars=parsed_doc.total_chars,
            total_words=parsed_doc.total_words,
            message=f"Arquivo processado com sucesso. {indexed_count} chunks indexados."
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erro ao processar arquivo: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro interno ao processar arquivo: {str(e)}"
        )


@router.post(
    "/upload-batch",
    response_model=List[FileUploadResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Upload múltiplos documentos",
    description="Faz upload de múltiplos arquivos de uma vez."
)
async def upload_batch_files(
    files: List[UploadFile] = File(..., description="Arquivos para processar"),
    organization_id: Optional[str] = Form(None, description="ID da organização"),
    project_id: Optional[str] = Form(None, description="ID do projeto"),
    current_user: TokenData = Depends(verify_token)
) -> List[FileUploadResponse]:
    """Upload em lote de múltiplos arquivos"""
    results = []

    for file in files:
        try:
            result = await upload_and_process_file(
                file=file,
                organization_id=organization_id,
                project_id=project_id,
                current_user=current_user
            )
            results.append(result)
        except HTTPException as e:
            # Adiciona resultado de erro para este arquivo
            results.append(FileUploadResponse(
                success=False,
                file_id="",
                file_name=file.filename or "unknown",
                file_type=file.content_type or "unknown",
                file_size=0,
                chunks_indexed=0,
                total_chars=0,
                total_words=0,
                message=e.detail
            ))

    return results


@router.post(
    "/parse-preview",
    summary="Preview do parsing sem indexar",
    description="Processa o arquivo e retorna o texto extraído sem indexar no RAG."
)
async def parse_file_preview(
    file: UploadFile = File(..., description="Arquivo para processar"),
    max_chars: int = Form(5000, description="Máximo de caracteres no preview"),
    current_user: TokenData = Depends(verify_token)
) -> Dict[str, Any]:
    """
    Faz preview do parsing sem indexar.
    Útil para visualizar como o texto será extraído.
    """
    try:
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Nome do arquivo não fornecido"
            )

        file_path = Path(file.filename)
        file_content = await file.read()

        # Processar arquivo
        parsed_doc = await get_parser_for_file(
            file_path=file_path,
            file_content=file_content,
            mime_type=file.content_type
        )

        if parsed_doc is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Formato não suportado"
            )

        if not parsed_doc.success:
            return {
                "success": False,
                "error": parsed_doc.error_message,
                "file_name": file.filename
            }

        # Truncar preview se necessário
        preview_text = parsed_doc.full_text[:max_chars]
        if len(parsed_doc.full_text) > max_chars:
            preview_text += f"\n\n... (truncado, {len(parsed_doc.full_text) - max_chars} caracteres adicionais)"

        return {
            "success": True,
            "file_name": file.filename,
            "file_type": parsed_doc.file_type,
            "file_size": parsed_doc.file_size,
            "total_pages": parsed_doc.total_pages,
            "total_chars": parsed_doc.total_chars,
            "total_words": parsed_doc.total_words,
            "total_chunks": len(parsed_doc.chunks),
            "metadata": parsed_doc.metadata,
            "preview_text": preview_text
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erro ao fazer preview: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.delete(
    "/{file_id}",
    summary="Remove arquivo do índice",
    description="Remove todos os chunks de um arquivo do índice RAG."
)
async def delete_file_from_index(
    file_id: str,
    current_user: TokenData = Depends(verify_token)
) -> Dict[str, Any]:
    """Remove arquivo e seus chunks do índice"""
    try:
        # Buscar e deletar chunks pelo file_id
        deleted_count = await vector_store_service.delete_by_metadata(
            collection_name="documents",
            filter_key="file_id",
            filter_value=file_id
        )

        return {
            "success": True,
            "file_id": file_id,
            "chunks_deleted": deleted_count,
            "message": f"Arquivo removido. {deleted_count} chunks deletados."
        }

    except Exception as e:
        logger.error(f"Erro ao deletar arquivo {file_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
