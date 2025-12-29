"""
OpenAPI Processor (Processor Pattern)

Orquestra todo o fluxo de importação e transformação.
Design Pattern: Template Method + Composite

Suporta dois modos de processamento:
- Síncrono: Processamento direto (padrão para poucos endpoints)
- Assíncrono: Via Kafka (para APIs grandes ou quando habilitado)
"""
import logging
from typing import Dict, Any, Optional, List

from app.use_cases.import_openapi.use_case import ImportOpenAPIUseCase
from app.use_cases.import_openapi.schemas import (
    ImportFromJSONInput,
    ImportFromURLInput,
    ImportFromDomainInput
)
from app.use_cases.transform_openapi.use_case import TransformOpenAPIUseCase
from app.use_cases.transform_openapi.schemas import TransformOpenAPIInput
from app.configs.settings import kafka_settings

logger = logging.getLogger(__name__)

# Threshold para usar processamento assíncrono
ASYNC_THRESHOLD_ENDPOINTS = 10


class OpenAPIProcessor:
    """
    Processor que orquestra importação e transformação.
    
    Design Patterns:
    - Template Method: Define o fluxo de processamento
    - Composite: Combina múltiplos use cases
    - Facade: Simplifica interface complexa
    
    Responsabilidade: Orquestrar pipeline completo
    
    Modos de operação:
    - Síncrono: Para APIs menores ou quando Kafka desabilitado
    - Assíncrono: Via Kafka para APIs grandes (>10 endpoints)
    """
    
    def __init__(
        self,
        import_use_case: ImportOpenAPIUseCase,
        transform_use_case: TransformOpenAPIUseCase
    ):
        """
        Inicializa o processor.
        
        Args:
            import_use_case: Use case de importação
            transform_use_case: Use case de transformação
        """
        self._import_uc = import_use_case
        self._transform_uc = transform_use_case
        self._async_service = None
    
    async def _get_async_service(self):
        """Lazy load do serviço async."""
        if self._async_service is None:
            from app.services.async_transformation_service import get_async_transformation_service
            self._async_service = get_async_transformation_service()
        return self._async_service
    
    def _should_use_async(self, openapi_spec: Dict[str, Any]) -> bool:
        """
        Determina se deve usar processamento assíncrono.
        
        Args:
            openapi_spec: Spec OpenAPI
            
        Returns:
            True se deve usar Kafka
        """
        if not kafka_settings.kafka_enabled:
            return False
        
        # Conta endpoints
        paths = openapi_spec.get('paths', {})
        endpoint_count = 0
        for path, methods in paths.items():
            for method in ['get', 'post', 'put', 'patch', 'delete', 'options', 'head']:
                if method in methods:
                    endpoint_count += 1
        
        return endpoint_count >= ASYNC_THRESHOLD_ENDPOINTS
    
    async def process_from_json(
        self,
        json_data: Dict[str, Any],
        integration_name: Optional[str] = None,
        display_name: Optional[str] = None,
        categories: Optional[List[str]] = None,
        user_id: Optional[str] = None,
        force_async: bool = False
    ) -> Dict[str, Any]:
        """
        Processa OpenAPI a partir de JSON.
        
        Template Method: define o fluxo
        1. Import (JSON -> OpenAPISpec)
        2. Transform (OpenAPISpec -> CustomIntegrationSpec)
        3. Return resultado
        
        Args:
            json_data: Dicionário com OpenAPI
            integration_name: Nome da integração
            display_name: Nome de display
            categories: Categorias
            user_id: ID do usuário para tracking
            force_async: Forçar processamento assíncrono via Kafka
            
        Returns:
            Dict com resultado da transformação (ou job_id se async)
        """
        logger.info("🔄 Processing OpenAPI from JSON...")
        
        # Verifica se deve usar processamento assíncrono
        use_async = force_async or self._should_use_async(json_data)
        
        if use_async:
            return await self._process_async(
                json_data=json_data,
                integration_name=integration_name,
                display_name=display_name,
                categories=categories,
                user_id=user_id
            )
        
        # Processamento síncrono (padrão para APIs menores)
        # Step 1: Import
        import_input = ImportFromJSONInput(
            json_data=json_data,
            integration_name=integration_name,
            display_name=display_name,
            categories=categories or []
        )
        import_output = await self._import_uc.execute_from_json(import_input)
        
        # Step 2: Transform (incluindo user_id para tracking no Qdrant)
        transform_input = TransformOpenAPIInput(
            spec=import_output.spec,
            integration_name=import_output.integration_name,
            display_name=import_output.display_name,
            categories=import_output.categories,
            user_id=user_id  # Propagar user_id
        )
        transform_output = await self._transform_uc.execute(transform_input)
        
        logger.info("✅ Processing completed (sync)")
        
        return transform_output.model_dump()
    
    async def _process_async(
        self,
        json_data: Dict[str, Any],
        integration_name: Optional[str] = None,
        display_name: Optional[str] = None,
        categories: Optional[List[str]] = None,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Processa OpenAPI de forma assíncrona via Kafka.
        
        Args:
            json_data: Dicionário com OpenAPI
            integration_name: Nome da integração
            display_name: Nome de display
            categories: Categorias
            user_id: ID do usuário
            
        Returns:
            Dict com job_id para tracking
        """
        logger.info("🚀 Iniciando processamento assíncrono via Kafka...")
        
        async_service = await self._get_async_service()
        
        job_id = await async_service.submit_transformation(
            openapi_spec=json_data,
            integration_name=integration_name,
            display_name=display_name,
            categories=categories,
            user_id=user_id
        )
        
        # Conta endpoints para resposta
        paths = json_data.get('paths', {})
        endpoint_count = 0
        for path, methods in paths.items():
            for method in ['get', 'post', 'put', 'patch', 'delete', 'options', 'head']:
                if method in methods:
                    endpoint_count += 1
        
        logger.info(f"✅ Job criado: {job_id} ({endpoint_count} endpoints)")
        
        return {
            "success": True,
            "async": True,
            "job_id": job_id,
            "status": "processing",
            "message": f"Transformação iniciada. {endpoint_count} endpoints serão processados assincronamente.",
            "metadata": {
                "endpoints_count": endpoint_count,
                "integration_name": integration_name,
                "processing_mode": "kafka_async"
            }
        }
    
    async def process_from_url(
        self,
        url: str,
        integration_name: Optional[str] = None,
        display_name: Optional[str] = None,
        categories: Optional[List[str]] = None,
        user_id: Optional[str] = None,
        force_async: bool = False
    ) -> Dict[str, Any]:
        """
        Processa OpenAPI a partir de URL.
        
        Args:
            url: URL do OpenAPI spec
            integration_name: Nome da integração
            display_name: Nome de display
            categories: Categorias
            user_id: ID do usuário
            force_async: Forçar processamento assíncrono via Kafka
        """
        logger.info(f"🔄 Processing OpenAPI from URL: {url} (user_id: {user_id})")
        
        # Step 1: Import
        import_input = ImportFromURLInput(
            url=url,
            integration_name=integration_name,
            display_name=display_name,
            categories=categories or []
        )
        import_output = await self._import_uc.execute_from_url(import_input)
        
        # Verifica se deve usar processamento assíncrono
        spec_dict = import_output.spec.to_dict()
        use_async = force_async or self._should_use_async(spec_dict)
        
        if use_async:
            return await self._process_async(
                json_data=spec_dict,
                integration_name=import_output.integration_name,
                display_name=import_output.display_name,
                categories=import_output.categories,
                user_id=user_id
            )
        
        # Step 2: Transform (síncrono)
        transform_input = TransformOpenAPIInput(
            spec=import_output.spec,
            integration_name=import_output.integration_name,
            display_name=import_output.display_name,
            categories=import_output.categories,
            user_id=user_id
        )
        transform_output = await self._transform_uc.execute(transform_input)
        
        logger.info("✅ Processing completed (sync)")
        
        return transform_output.model_dump()
    
    async def process_from_domain(
        self,
        domain: str,
        integration_name: Optional[str] = None,
        display_name: Optional[str] = None,
        categories: Optional[List[str]] = None,
        user_id: Optional[str] = None,
        force_async: bool = False
    ) -> Dict[str, Any]:
        """
        Processa OpenAPI com auto-discovery.
        
        Args:
            domain: Domínio para auto-discovery
            integration_name: Nome da integração
            display_name: Nome de display
            categories: Categorias
            user_id: ID do usuário
            force_async: Forçar processamento assíncrono via Kafka
        """
        logger.info(f"🔄 Processing OpenAPI from domain: {domain} (user_id: {user_id})")
        
        # Step 1: Import
        import_input = ImportFromDomainInput(
            domain=domain,
            integration_name=integration_name,
            display_name=display_name,
            categories=categories or []
        )
        import_output = await self._import_uc.execute_from_domain(import_input)
        
        # Verifica se deve usar processamento assíncrono
        spec_dict = import_output.spec.to_dict()
        use_async = force_async or self._should_use_async(spec_dict)
        
        if use_async:
            return await self._process_async(
                json_data=spec_dict,
                integration_name=import_output.integration_name,
                display_name=import_output.display_name,
                categories=import_output.categories,
                user_id=user_id
            )
        
        # Step 2: Transform (síncrono)
        transform_input = TransformOpenAPIInput(
            spec=import_output.spec,
            integration_name=import_output.integration_name,
            display_name=import_output.display_name,
            categories=import_output.categories,
            user_id=user_id
        )
        transform_output = await self._transform_uc.execute(transform_input)
        
        logger.info("✅ Processing completed (sync)")
        
        return transform_output.model_dump()
    
    async def process_from_json_async(
        self,
        json_data: Dict[str, Any],
        integration_name: Optional[str] = None,
        display_name: Optional[str] = None,
        categories: Optional[List[str]] = None,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Força processamento assíncrono via Kafka.
        
        Útil para APIs grandes onde o caller quer apenas
        iniciar o job e não aguardar a conclusão.
        
        Args:
            json_data: Dicionário com OpenAPI
            integration_name: Nome da integração
            display_name: Nome de display
            categories: Categorias
            user_id: ID do usuário
            
        Returns:
            Dict com job_id para tracking
        """
        return await self.process_from_json(
            json_data=json_data,
            integration_name=integration_name,
            display_name=display_name,
            categories=categories,
            user_id=user_id,
            force_async=True
        )
