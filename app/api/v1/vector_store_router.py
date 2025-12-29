"""
Vector Store Router (API v1)

Endpoints para operações com vector database.
"""
import logging
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, HTTPException, UploadFile, File, Form, status, Depends

from app.services.vector_store_service import VectorStoreService
from app.factories.embedding_factory import EmbeddingFactory
from app.implementations.vector_stores.qdrant_client import get_qdrant_client
from app.commons.auth import verify_token, TokenData
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/vector-store", tags=["Vector Store"])

# Instância do serviço
vector_store_service = VectorStoreService(EmbeddingFactory.create())


@router.post(
    "/upload-files",
    status_code=status.HTTP_200_OK,
    summary="Upload Files to Vector Store",
    description="""
    Faz upload de múltiplos arquivos e os armazena no vector database.

    - Processa arquivos de texto (.txt, .md, .json, .yaml, .yml)
    - Gera embeddings automaticamente
    - Armazena metadados dos arquivos
    - Retorna IDs dos pontos armazenados
    
    Requer autenticação via Bearer token.
    """
)
async def upload_files_to_vector_store(
    files: List[UploadFile] = File(..., description="Arquivos para armazenar"),
    metadata: Optional[str] = Form(None, description="Metadados JSON adicionais (opcional)"),
    current_user: TokenData = Depends(verify_token)
) -> Dict[str, Any]:
    """Upload múltiplos arquivos para o vector store."""
    try:
        if not files:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Nenhum arquivo enviado"
            )

        # Validar tipos de arquivo
        allowed_extensions = {'.txt', '.md', '.json', '.yaml', '.yml', '.py', '.js', '.ts', '.pdf'}

        files_data = []
        for file in files:
            # Validar extensão
            filename = file.filename.lower() if file.filename else ""
            if not any(filename.endswith(ext) for ext in allowed_extensions):
                logger.warning(f"Arquivo ignorado (tipo não suportado): {filename}")
                continue

            # Ler conteúdo
            content = await file.read()
            content_str = ""

            try:
                if filename.endswith('.pdf'):
                    # Processar PDF
                    try:
                        import fitz  # PyMuPDF
                        pdf_document = fitz.open(stream=content, filetype="pdf")
                        text_content = []
                        for page_num in range(len(pdf_document)):
                            page = pdf_document.load_page(page_num)
                            text_content.append(page.get_text())
                        content_str = "\n".join(text_content)
                        pdf_document.close()
                        logger.info(f"PDF processado com sucesso: {filename} ({len(text_content)} páginas)")
                    except ImportError:
                        logger.warning(f"PyMuPDF não disponível, pulando PDF: {filename}")
                        continue
                    except Exception as pdf_error:
                        logger.warning(f"Erro ao processar PDF {filename}: {pdf_error}")
                        continue
                else:
                    # Processar arquivos de texto
                    content_str = content.decode('utf-8')

            except UnicodeDecodeError:
                logger.warning(f"Arquivo ignorado (encoding inválido): {filename}")
                continue
            except Exception as e:
                logger.warning(f"Erro ao processar arquivo {filename}: {e}")
                continue

            # Verificar se conseguimos extrair texto
            if not content_str.strip():
                logger.warning(f"Arquivo ignorado (conteúdo vazio): {filename}")
                continue

            # Preparar dados do arquivo
            file_metadata = {"filename": file.filename, "file_type": filename.split('.')[-1] if '.' in filename else 'unknown'}
            if metadata:
                try:
                    import json
                    extra_metadata = json.loads(metadata)
                    file_metadata.update(extra_metadata)
                except json.JSONDecodeError:
                    logger.warning("Metadados JSON inválidos, ignorando")

            files_data.append({
                "content": content_str,
                "filename": file.filename,
                "metadata": file_metadata
            })

        if not files_data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Nenhum arquivo válido encontrado"
            )

        # Armazenar no vector store
        stored_ids = await vector_store_service.store_file_batch(files_data)

        return {
            "success": True,
            "message": f"{len(stored_ids)} arquivos armazenados com sucesso",
            "stored_files": len(stored_ids),
            "total_files": len(files),
            "stored_ids": stored_ids
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Erro no upload: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro interno: {str(e)}"
        )


@router.get(
    "/search",
    summary="Search Vector Store",
    description="""
    Busca no vector store por especificações similares.

    - Busca baseada em filtros de metadados
    - Suporte a filtros por integração
    - Retorna especificações encontradas
    
    Requer autenticação via Bearer token.
    """
)
async def search_vector_store(
    integration_name: Optional[str] = None,
    limit: int = 10,
    current_user: TokenData = Depends(verify_token)
) -> Dict[str, Any]:
    """Busca no vector store."""
    try:
        results = vector_store_service.search_similar_specs(
            query="",  # Placeholder para busca baseada em filtros
            limit=limit,
            integration_filter=integration_name
        )

        return {
            "success": True,
            "results": results,
            "count": len(results)
        }

    except Exception as e:
        logger.exception(f"Erro na busca: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro na busca: {str(e)}"
        )


@router.get(
    "/stats",
    summary="Vector Store Statistics",
    description="""
    Retorna estatísticas do vector store.
    
    Requer autenticação via Bearer token.
    """
)
async def get_vector_store_stats(
    current_user: TokenData = Depends(verify_token)
) -> Dict[str, Any]:
    """Estatísticas do vector store."""
    try:

        info = get_qdrant_client().get_collection_info()

        return {
            "success": True,
            "collection": info["name"],
            "points_count": info["points_count"],
            "vector_size": info["vector_size"],
            "distance_metric": info["distance_metric"]
        }

    except Exception as e:
        logger.exception(f"Erro ao obter estatísticas: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao obter estatísticas: {str(e)}"
        )


@router.get(
    "/user-yamls/{user_id}",
    summary="Get Organization YAMLs",
    description="""
    Busca todos os YAMLs gerados por uma organização específica.
    
    - Filtra por organization_id nos metadados do Qdrant
    - Retorna YAMLs com embeddings
    - Inclui metadados completos (auth, endpoints, etc.)
    - Todos os usuários da mesma organização veem os mesmos YAMLs
    
    Nota: user_id no path é mantido por compatibilidade, mas representa organization_id
    
    Requer autenticação via Bearer token.
    """
)
async def get_user_yamls(
    user_id: str,
    current_user: TokenData = Depends(verify_token)
) -> Dict[str, Any]:
    """Busca YAMLs gerados por uma organização específica."""
    try:
        from qdrant_client.models import Filter, FieldCondition, MatchValue
        from qdrant_client.http.exceptions import UnexpectedResponse
        
        qdrant = get_qdrant_client()
        
        try:
            # Garantir que a collection existe
            qdrant._ensure_collection_exists()
            
            # Buscar pontos filtrados por organization_id
            scroll_result = qdrant.client.scroll(
                collection_name=qdrant.collection_name,
                scroll_filter=Filter(
                    must=[
                        FieldCondition(
                            key="organization_id",
                            match=MatchValue(value=user_id)
                        )
                    ]
                ),
                limit=100,  # Limitar a 100 results por página
                with_payload=True,
                with_vectors=False  # Não precisamos dos vetores
            )
            
            points, next_page_offset = scroll_result
            
        except UnexpectedResponse as e:
            # Collection não existe - retornar lista vazia ao invés de erro
            if "doesn't exist" in str(e) or "not found" in str(e).lower():
                logger.warning(f"⚠️ Collection não existe ainda. Retornando lista vazia para organization_id: {user_id}")
                return {
                    "success": True,
                    "user_id": user_id,
                    "organization_id": user_id,
                    "count": 0,
                    "yamls": [],
                    "has_more": False,
                    "message": "Nenhum YAML gerado ainda. Use o Chat Conversacional para criar sua primeira API!"
                }
            raise
        
        # Formatar resultados
        yamls = []
        for point in points:
            yamls.append({
                "id": point.id,
                "integration_name": point.payload.get("integration_name"),
                "title": point.payload.get("title"),
                "version": point.payload.get("version"),
                "base_url": point.payload.get("base_url"),
                "auth_mode": point.payload.get("auth_mode"),
                "endpoints_count": point.payload.get("endpoints_count"),
                "categories": point.payload.get("categories", []),
                "stored_at": point.payload.get("stored_at"),
                "created_at": point.payload.get("created_at"),  # Se existir
            })
        
        logger.info(f"📊 Encontrados {len(yamls)} YAMLs para organization_id: {user_id}")
        
        return {
            "success": True,
            "user_id": user_id,
            "organization_id": user_id,
            "count": len(yamls),
            "yamls": yamls,
            "has_more": next_page_offset is not None
        }
        
    except Exception as e:
        logger.exception(f"❌ Erro ao buscar YAMLs da organização: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao buscar YAMLs: {str(e)}"
        )


@router.get(
    "/yaml/{point_id}",
    summary="Get Full YAML Content",
    description="""
    Retorna o conteúdo completo do YAML de um ponto específico no Qdrant.
    
    - Busca por ID do ponto
    - Retorna o YAML completo pronto para salvar como provider
    - Inclui todos os metadados necessários (auth, syncs, pagination, etc.)
    
    Requer autenticação via Bearer token.
    """
)
async def get_yaml_content(
    point_id: str,
    current_user: TokenData = Depends(verify_token)
) -> Dict[str, Any]:
    """Retorna o conteúdo completo do YAML de um ponto específico."""
    try:
        logger.info(f"🔍 Buscando YAML com ID: {point_id}")
        qdrant = get_qdrant_client()
        
        # Buscar ponto específico por ID
        try:
            points = qdrant.client.retrieve(
                collection_name=qdrant.collection_name,
                ids=[point_id],
                with_payload=True,
                with_vectors=False
            )
            logger.info(f"📊 Qdrant retornou {len(points)} ponto(s)")
        except Exception as retrieve_error:
            logger.error(f"❌ Erro ao buscar no Qdrant: {retrieve_error}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Erro ao buscar no Qdrant: {str(retrieve_error)}"
            )
        
        if not points:
            logger.warning(f"⚠️ Nenhum ponto encontrado com ID: {point_id}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"YAML com ID {point_id} não encontrado no Qdrant"
            )
        
        point = points[0]
        logger.info(f"📦 Payload keys: {list(point.payload.keys())}")
        
        yaml_content = point.payload.get("yaml_content")
        
        if not yaml_content:
            logger.error(f"❌ Campo 'yaml_content' não encontrado no payload")
            logger.debug(f"Payload disponível: {point.payload.keys()}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conteúdo YAML não encontrado no ponto. Payload não contém 'yaml_content'"
            )
        
        logger.info(f"✅ YAML {point_id} recuperado com sucesso ({len(yaml_content)} caracteres)")
        
        return {
            "success": True,
            "id": point_id,
            "integration_name": point.payload.get("integration_name"),
            "yaml_content": yaml_content,
            "metadata": {
                "title": point.payload.get("title"),
                "version": point.payload.get("version"),
                "base_url": point.payload.get("base_url"),
                "auth_mode": point.payload.get("auth_mode"),
                "endpoints_count": point.payload.get("endpoints_count"),
                "categories": point.payload.get("categories", []),
                "stored_at": point.payload.get("stored_at"),
                "user_id": point.payload.get("user_id")
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"❌ Erro inesperado ao buscar conteúdo YAML: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao buscar YAML: {str(e)}"
        )


@router.put(
    "/yaml/{point_id}",
    summary="Update YAML Content",
    description="""
    Atualiza o conteúdo de um YAML existente no Qdrant.
    
    - Atualiza o conteúdo YAML e regenera embedding
    - Mantém o mesmo ID do ponto
    - Preserva metadados existentes
    
    Requer autenticação via Bearer token.
    """
)
async def update_yaml(
    point_id: str,
    request: Dict[str, Any],
    current_user: TokenData = Depends(verify_token)
) -> Dict[str, Any]:
    """Atualiza o conteúdo de um YAML no Qdrant."""
    try:
        from app.factories.embedding_factory import EmbeddingFactory
        
        logger.info(f"🔄 Atualizando YAML com ID: {point_id}")
        
        yaml_content = request.get("yaml_content")
        integration_name = request.get("integration_name")
        organization_id = request.get("organization_id")
        active = request.get("active")  # ← Nova flag
        
        if not yaml_content:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="yaml_content é obrigatório"
            )
        
        qdrant = get_qdrant_client()
        
        # Buscar ponto existente para preservar metadados
        points = qdrant.client.retrieve(
            collection_name=qdrant.collection_name,
            ids=[point_id],
            with_payload=True,
            with_vectors=False
        )
        
        if not points:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"YAML com ID {point_id} não encontrado"
            )
        
        existing_payload = points[0].payload
        
        # Gerar novo embedding para o YAML atualizado
        embedding_provider = EmbeddingFactory.create()
        embeddings = await embedding_provider.generate_embeddings([yaml_content])
        new_embedding = embeddings[0]
        
        # Atualizar payload preservando metadados
        updated_payload = {
            **existing_payload,
            "yaml_content": yaml_content,
            "integration_name": integration_name or existing_payload.get("integration_name"),
            "organization_id": organization_id or existing_payload.get("organization_id"),
            "updated_at": "now"
        }
        
        # Atualizar flag active se fornecida
        if active is not None:
            updated_payload["active"] = active
        
        # Atualizar ponto no Qdrant
        from qdrant_client.models import PointStruct
        
        qdrant.client.upsert(
            collection_name=qdrant.collection_name,
            points=[
                PointStruct(
                    id=point_id,
                    vector=new_embedding,
                    payload=updated_payload
                )
            ]
        )
        
        logger.info(f"✅ YAML {point_id} atualizado com sucesso")
        
        return {
            "success": True,
            "id": point_id,
            "message": "YAML atualizado com sucesso"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"❌ Erro ao atualizar YAML: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao atualizar YAML: {str(e)}"
        )


@router.delete(
    "/yaml/{point_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete YAML from Qdrant",
    description="""
    Deleta um YAML específico do Qdrant pelo ID do ponto.
    
    - Remove o ponto da coleção do Qdrant
    - Retorna confirmação de exclusão
    
    Requer autenticação via Bearer token.
    """
)
async def delete_yaml(
    point_id: str,
    current_user: TokenData = Depends(verify_token)
) -> Dict[str, Any]:
    """Deleta um YAML do Qdrant."""
    try:
        logger.info(f"🗑️ Deletando YAML com ID: {point_id}")
        qdrant = get_qdrant_client()
        
        # Verificar se o ponto existe antes de deletar
        try:
            points = qdrant.client.retrieve(
                collection_name=qdrant.collection_name,
                ids=[point_id],
                with_payload=False,
                with_vectors=False
            )
            
            if not points:
                logger.warning(f"⚠️ Ponto {point_id} não encontrado para deletar")
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"YAML com ID {point_id} não encontrado"
                )
        except Exception as retrieve_error:
            if "404" in str(retrieve_error):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"YAML com ID {point_id} não encontrado"
                )
            raise
        
        # Deletar o ponto
        qdrant.client.delete(
            collection_name=qdrant.collection_name,
            points_selector=[point_id]
        )
        
        logger.info(f"✅ YAML {point_id} deletado com sucesso do Qdrant")
        
        return {
            "success": True,
            "message": f"YAML {point_id} deletado com sucesso",
            "id": point_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"❌ Erro ao deletar YAML: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao deletar YAML: {str(e)}"
        )


@router.get(
    "/active-providers",
    status_code=status.HTTP_200_OK,
    summary="Get Active Providers from Qdrant",
    description="""
    Busca todos os providers ativos do Qdrant.
    
    - Filtra por active=true
    - Opcionalmente filtra por organization_id
    - Retorna lista de providers com metadados
    """
)
async def get_active_providers(
    organization_id: Optional[str] = None
) -> Dict[str, Any]:
    """Busca providers ativos do Qdrant."""
    try:
        logger.info(f"🔍 Buscando providers ativos (organization_id: {organization_id})")
        qdrant = get_qdrant_client()
        
        # Construir filtros
        from qdrant_client.models import Filter, FieldCondition, MatchValue
        
        must_conditions = [
            FieldCondition(
                key="active",
                match=MatchValue(value=True)
            ),
            FieldCondition(
                key="content_type",
                match=MatchValue(value="yaml_spec")
            )
        ]
        
        # Adicionar filtro de organization_id se fornecido
        if organization_id:
            must_conditions.append(
                FieldCondition(
                    key="organization_id",
                    match=MatchValue(value=organization_id)
                )
            )
        
        filter_query = Filter(must=must_conditions)
        
        # Buscar no Qdrant (scroll para pegar todos)
        points, _ = qdrant.client.scroll(
            collection_name=qdrant.collection_name,
            scroll_filter=filter_query,
            limit=100,  # Ajustar conforme necessário
            with_payload=True,
            with_vectors=False
        )
        
        # Processar resultados
        providers = []
        for point in points:
            payload = point.payload or {}
            
            # Extrair informações do provider
            provider_data = {
                "id": str(point.id),
                "name": payload.get("integration_name", ""),
                "display_name": payload.get("title", payload.get("integration_name", "")),
                "description": payload.get("description", ""),
                "auth_mode": payload.get("auth_mode", "UNKNOWN"),
                "categories": payload.get("categories", []),
                "base_url": payload.get("base_url", ""),
                "endpoints_count": payload.get("endpoints_count", 0),
                "version": payload.get("version", ""),
                "yaml_content": payload.get("yaml_content", ""),
                "stored_at": payload.get("stored_at", ""),
                "organization_id": payload.get("organization_id", ""),
                "active": payload.get("active", False)
            }
            
            providers.append(provider_data)
        
        logger.info(f"✅ Encontrados {len(providers)} providers ativos")
        
        return {
            "success": True,
            "count": len(providers),
            "providers": providers,
            "organization_id": organization_id
        }
        
    except Exception as e:
        logger.exception(f"❌ Erro ao buscar providers ativos: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao buscar providers ativos: {str(e)}"
        )


@router.get(
    "/active-providers",
    status_code=status.HTTP_200_OK,
    summary="Get Active Providers from Qdrant",
    description="""
    Busca todos os providers ativos (com flag active=true) do Qdrant.
    
    - Filtra por organization_id se fornecido
    - Retorna apenas YAMLs marcados como ativos
    - Usado para listar providers disponíveis
    
    Requer autenticação via Bearer token.
    """
)
async def get_active_providers(
    organization_id: Optional[str] = None,
    current_user: TokenData = Depends(verify_token)
) -> Dict[str, Any]:
    """Busca providers ativos do Qdrant."""
    try:
        logger.info(f"🔍 Buscando providers ativos (organization_id: {organization_id})")
        qdrant = get_qdrant_client()
        
        # Construir filtros
        from qdrant_client.models import Filter, FieldCondition, MatchValue
        
        must_conditions = [
            FieldCondition(key="active", match=MatchValue(value=True)),
            FieldCondition(key="content_type", match=MatchValue(value="yaml_spec"))
        ]
        
        if organization_id:
            must_conditions.append(
                FieldCondition(key="organization_id", match=MatchValue(value=organization_id))
            )
        
        filter_conditions = Filter(must=must_conditions)
        
        # Buscar pontos ativos
        scroll_result = qdrant.client.scroll(
            collection_name=qdrant.collection_name,
            scroll_filter=filter_conditions,
            limit=100,  # Limite razoável de providers
            with_payload=True,
            with_vectors=False
        )
        
        points = scroll_result[0] if scroll_result else []
        
        # Processar resultados
        providers = []
        for point in points:
            payload = point.payload or {}
            
            # Extrair informações do provider
            provider = {
                "id": str(point.id),
                "integration_name": payload.get("integration_name", "unknown"),
                "title": payload.get("title", ""),
                "version": payload.get("version", ""),
                "base_url": payload.get("base_url", ""),
                "auth_mode": payload.get("auth_mode", ""),
                "endpoints_count": payload.get("endpoints_count", 0),
                "categories": payload.get("categories", []),
                "yaml_content": payload.get("yaml_content", ""),
                "stored_at": payload.get("stored_at", ""),
                "active": payload.get("active", False)
            }
            providers.append(provider)
        
        logger.info(f"✅ Encontrados {len(providers)} providers ativos")
        
        return {
            "success": True,
            "count": len(providers),
            "providers": providers,
            "organization_id": organization_id
        }
        
    except Exception as e:
        logger.exception(f"❌ Erro ao buscar providers ativos: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao buscar providers ativos: {str(e)}"
        )
