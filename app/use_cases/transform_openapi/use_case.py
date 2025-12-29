"""
Transform OpenAPI Use Case

Caso de uso para transformar OpenAPI em formato customizado usando IA.
Padrão: Use Case (Application Layer)
"""
import logging

from app.interfaces.openapi_transformer import IOpenAPITransformer
from app.domains.transformation_context import TransformationContext
from app.use_cases.transform_openapi.schemas import (
    TransformOpenAPIInput,
    TransformOpenAPIOutput
)
from app.configs.settings import output_settings
from app.utils.yaml_saver import YAMLSaver
from app.services.vector_store_service import VectorStoreService
from app.factories.embedding_factory import EmbeddingFactory

logger = logging.getLogger(__name__)


class TransformOpenAPIUseCase:
    """
    Use Case: Transformar OpenAPI em formato customizado.
    
    Responsabilidade: Orquestrar transformação semântica
    usando LLM para inferir metadados e estruturas.
    """
    
    def __init__(self, transformer: IOpenAPITransformer):
        """
        Inicializa o use case.

        Args:
            transformer: Implementação do transformer (dependency injection)
        """
        self._transformer = transformer
        # Inicializar vector store service
        self._vector_store = VectorStoreService(
            EmbeddingFactory.create()
        )
    
    async def execute(self, input_data: TransformOpenAPIInput) -> TransformOpenAPIOutput:
        """
        Executa transformação semântica.
        
        Args:
            input_data: Input com OpenAPISpec e metadados
            
        Returns:
            TransformOpenAPIOutput: Resultado da transformação
        """
        logger.info(f"🔄 Transforming OpenAPI: {input_data.spec.title}")
        
        # Cria contexto para transformação
        context = TransformationContext(
            openapi_spec=input_data.spec.to_dict(),
            integration_name=input_data.integration_name,
            display_name=input_data.display_name,
            categories=input_data.categories
        )
        
        # Transforma usando LLM
        logger.debug("🤖 Starting semantic transformation with LLM...")
        custom_spec = await self._transformer.transform(context)
        logger.debug("✅ Transformation completed")
        
        # Gera YAML
        yaml_content = custom_spec.to_yaml()
        
        # Salva YAML em disco (se configurado)
        saved_path = None
        if output_settings.save_generated_yamls:
            logger.debug(f"💾 Salvando YAML em: {output_settings.yaml_output_dir}")
            saver = YAMLSaver(output_dir=output_settings.yaml_output_dir)
            saved_path = saver.save(
                integration_name=custom_spec.integration_name,
                yaml_content=yaml_content,
                add_timestamp=False  # Não adiciona timestamp por padrão
            )


            # Não falha a operação principal
        
        # Conta endpoints (métodos HTTP), não paths
        endpoints_count = sum(len(methods) for methods in custom_spec.syncs.values())

        # Monta resultado
        result = TransformOpenAPIOutput(
            success=True,
            integration_name=custom_spec.integration_name,
            yaml_content=yaml_content,
            metadata={
                "version": input_data.spec.version,
                "title": input_data.spec.title,
                "base_url": input_data.spec.base_url,
                "auth_mode": custom_spec.auth_config.mode.value,
                "endpoints_count": endpoints_count,
                "saved_to_file": saved_path is not None,
                "file_path": saved_path
            },
            custom_spec=custom_spec
        )

        try:
            # Preparar metadados com organization_id para tracking
            qdrant_metadata = {
                "version": input_data.spec.version,
                "title": input_data.spec.title,
                "base_url": input_data.spec.base_url,
                "auth_mode": custom_spec.auth_config.mode.value,
                "endpoints_count": endpoints_count,
                "categories": input_data.categories or []
            }
            
            # Adicionar organization_id se fornecido (user_id é mantido para compatibilidade)
            if input_data.user_id:
                # user_id agora representa organization_id
                qdrant_metadata["organization_id"] = input_data.user_id
                logger.debug(f"📎 Armazenando YAML com organization_id: {input_data.user_id}")
            
            await self._vector_store.store_yaml_spec(
                yaml_content=yaml_content,
                metadata=qdrant_metadata,
                integration_name=custom_spec.integration_name
            )
            logger.info(f"🗃️ YAML stored in vector database: {custom_spec.integration_name}")
        except Exception as e:
            logger.warning(f"⚠️ Failed to store in vector DB: {e}")
        
        logger.info(f"✅ Successfully transformed: {custom_spec.integration_name}")
        if saved_path:
            logger.info(f"💾 YAML saved to: {saved_path}")
        
        return result

