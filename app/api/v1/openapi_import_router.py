"""
OpenAPI Import Router (API v1)

Endpoints para importação e transformação de OpenAPI.
"""
import json
import yaml
import logging
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Depends, status, UploadFile, File, Form

from app.commons.schemas import (
    ImportFromJSONRequest,
    ImportFromURLRequest,
    ImportFromDomainRequest,
    TransformationResult
)
from app.commons.openapi_processor.processor import OpenAPIProcessor
from app.dependencies import get_openapi_processor
from app.commons.exceptions.base_exceptions import (
    OpenAPIImportException,
    TransformationException
)
from app.commons.auth import verify_token, TokenData

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/openapi", tags=["OpenAPI Import & Transform"])


@router.post(
    "/import/json",
    response_model=TransformationResult,
    status_code=status.HTTP_200_OK,
    summary="Import from JSON",
    description="""
    Importa especificação OpenAPI diretamente de JSON e transforma com IA.
    
    - Recebe especificação OpenAPI completa
    - Valida e parseia
    - Transforma semanticamente usando LLM
    - Retorna YAML customizado
    
    Requer autenticação via Bearer token.
    """
)
async def import_from_json(
    request: ImportFromJSONRequest,
    processor: OpenAPIProcessor = Depends(get_openapi_processor),
    current_user: TokenData = Depends(verify_token)
) -> Dict[str, Any]:
    """Import OpenAPI from JSON."""
    try:
        result = await processor.process_from_json(
            json_data=request.get_openapi_spec(),
            integration_name=request.integration_name,
            display_name=request.display_name,
            categories=request.categories,
            user_id=request.user_id  # Passar user_id para tracking
        )
        return result
    except (OpenAPIImportException, TransformationException) as e:
        logger.error(f"Import error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.exception(f"Unexpected error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.post(
    "/import/url",
    response_model=TransformationResult,
    status_code=status.HTTP_200_OK,
    summary="Import from URL",
    description="""
    Importa especificação OpenAPI de uma URL e transforma com IA.
    
    - Busca OpenAPI de URL específica
    - Suporta JSON e YAML
    - Transforma semanticamente
    - Retorna YAML customizado
    
    Requer autenticação via Bearer token.
    """
)
async def import_from_url(
    request: ImportFromURLRequest,
    processor: OpenAPIProcessor = Depends(get_openapi_processor),
    current_user: TokenData = Depends(verify_token)
) -> Dict[str, Any]:
    """Import OpenAPI from URL."""
    try:
        result = await processor.process_from_url(
            url=request.url,
            integration_name=request.integration_name,
            display_name=request.display_name,
            categories=request.categories,
            user_id=request.user_id  # ✅ Passar user_id para tracking
        )
        return result
    except (OpenAPIImportException, TransformationException) as e:
        logger.error(f"Import error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.exception(f"Unexpected error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.post(
    "/import/domain",
    response_model=TransformationResult,
    status_code=status.HTTP_200_OK,
    summary="Import from Domain (Auto-discovery)",
    description="""
    Importa OpenAPI com auto-discovery de endpoints comuns.
    
    - Tenta 25 endpoints comuns automaticamente
    - Suporta JSON e YAML
    - Transforma semanticamente
    - Retorna YAML customizado
    
    Endpoints tentados:
    - /openapi.json, /v1/openapi.json, /api/v3/openapi.json, ...
    - /swagger.json, /api-docs, etc.
    
    Requer autenticação via Bearer token.
    """
)
async def import_from_domain(
    request: ImportFromDomainRequest,
    processor: OpenAPIProcessor = Depends(get_openapi_processor),
    current_user: TokenData = Depends(verify_token)
) -> Dict[str, Any]:
    """Import OpenAPI with auto-discovery."""
    try:
        result = await processor.process_from_domain(
            domain=request.domain,
            integration_name=request.integration_name,
            display_name=request.display_name,
            categories=request.categories,
            user_id=request.user_id  # ✅ Passar user_id para tracking
        )
        return result
    except (OpenAPIImportException, TransformationException) as e:
        logger.error(f"Import error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.exception(f"Unexpected error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.post(
    "/import/file",
    response_model=TransformationResult,
    status_code=status.HTTP_200_OK,
    summary="Import from File Upload",
    description="""
    Importa especificação OpenAPI de arquivo .json ou .yaml e transforma com IA.
    
    - Aceita upload de arquivo .json ou .yaml
    - Parseia automaticamente JSON/YAML
    - Transforma semanticamente usando LLM
    - Retorna YAML customizado
    
    Formatos aceitos:
    - openapi.json
    - swagger.json
    - openapi.yaml
    - openapi.yml
    
    Requer autenticação via Bearer token.
    """
)
async def import_from_file(
    file: UploadFile = File(..., description="Arquivo OpenAPI (.json ou .yaml)"),
    integration_name: Optional[str] = Form(None, description="Nome da integração (opcional)"),
    display_name: Optional[str] = Form(None, description="Nome de display (opcional)"),
    categories: Optional[str] = Form(None, description="Categorias separadas por vírgula (opcional)"),
    processor: OpenAPIProcessor = Depends(get_openapi_processor),
    current_user: TokenData = Depends(verify_token)
) -> Dict[str, Any]:
    """Import OpenAPI from uploaded file."""
    try:
        # Validar extensão do arquivo
        filename = file.filename.lower() if file.filename else ""
        if not any(filename.endswith(ext) for ext in ['.json', '.yaml', '.yml']):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Arquivo deve ser .json, .yaml ou .yml"
            )
        
        # Ler conteúdo do arquivo
        content = await file.read()
        content_str = content.decode('utf-8')
        
        # Parsear JSON ou YAML
        try:
            if filename.endswith('.json'):
                json_data = json.loads(content_str)
            else:  # .yaml ou .yml
                json_data = yaml.safe_load(content_str)
        except (json.JSONDecodeError, yaml.YAMLError) as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Erro ao parsear arquivo: {str(e)}"
            )
        
        # Processar categorias (se fornecidas)
        categories_list = None
        if categories:
            categories_list = [cat.strip() for cat in categories.split(',')]
        
        # Processar OpenAPI
        result = await processor.process_from_json(
            json_data=json_data,
            integration_name=integration_name,
            display_name=display_name,
            categories=categories_list
        )
        
        logger.info(f"✅ File imported successfully: {filename}")
        return result
        
    except HTTPException:
        raise
    except (OpenAPIImportException, TransformationException) as e:
        logger.error(f"Import error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.exception(f"Unexpected error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )

