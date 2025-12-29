"""
Interface: OpenAPI Transformer (Abstração)

Define o contrato para transformar OpenAPI em formato customizado.
"""
from abc import ABC, abstractmethod
from typing import Dict, Any

from app.domains.transformation_context import TransformationContext
from app.domains.custom_integration_spec import CustomIntegrationSpec


class IOpenAPITransformer(ABC):
    """
    Interface abstrata para transformar OpenAPI.
    
    Implementações: LLMSemanticTransformer
    Design Pattern: Strategy
    """
    
    @abstractmethod
    async def transform(
        self,
        context: TransformationContext
    ) -> CustomIntegrationSpec:
        """
        Transforma OpenAPI em formato customizado.
        
        Args:
            context: Contexto da transformação
            
        Returns:
            CustomIntegrationSpec com resultado
            
        Raises:
            TransformationException: Se falhar
        """
        pass

