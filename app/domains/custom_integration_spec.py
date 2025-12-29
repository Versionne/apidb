"""
Entidade do domínio: Especificação Customizada de Integração

Esta entidade representa o formato customizado de saída que será gerado
a partir da especificação OpenAPI, incluindo metadados de autenticação,
paginação, sincronização incremental, etc.
"""
import yaml
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from enum import Enum


class AuthMode(Enum):
    """Modos de autenticação suportados."""
    API_KEY = "API_KEY"
    OAUTH2 = "OAUTH2"
    BEARER = "BEARER"
    BASIC = "BASIC"
    NONE = "NONE"


class PaginationType(Enum):
    """Tipos de paginação."""
    QUERY = "query"
    BODY = "body"
    HEADER = "header"


class IncrementalType(Enum):
    """Tipos de sincronização incremental."""
    DATE_RANGE = "date_range"
    CURSOR = "cursor"
    TIMESTAMP = "timestamp"


@dataclass(frozen=True)
class AuthConfig:
    """Configuração de autenticação."""
    mode: AuthMode
    auth_params: Optional[Dict[str, str]] = None
    auth_in: Optional[str] = None
    authorization_url: Optional[str] = None
    token_url: Optional[str] = None
    scope_separator: Optional[str] = None
    authorization_params: Optional[Dict[str, str]] = None
    token_params: Optional[Dict[str, str]] = None
    refresh_params: Optional[Dict[str, str]] = None
    token_response: Optional[Dict[str, str]] = None
    disable_pkce: bool = False


@dataclass(frozen=True)
class PaginationConfig:
    """Configuração de paginação."""
    enabled: bool
    page_param: Optional[str] = None
    page_size_param: Optional[str] = None
    default_page_size: Optional[int] = None
    in_location: PaginationType = PaginationType.QUERY
    body_key: Optional[str] = None


@dataclass(frozen=True)
class IncrementalConfig:
    """Configuração de sincronização incremental."""
    enabled: bool
    type: Optional[IncrementalType] = None
    date_format: Optional[str] = None
    in_location: Optional[PaginationType] = None
    body_key: Optional[str] = None
    start_date_param: Optional[str] = None
    end_date_param: Optional[str] = None
    start_date_value: Optional[str] = None
    end_date_value: Optional[str] = None
    max_interval_days: Optional[int] = None
    cursor_param: Optional[str] = None


@dataclass(frozen=True)
class ResponseConfig:
    """Configuração de resposta."""
    response_key: Optional[str] = None
    response_type: str = "object"
    response_sub_single: Optional[List[str]] = None
    pk: Optional[List[str]] = None


@dataclass(frozen=True)
class EndpointSync:
    """Configuração de sincronização de um endpoint."""
    name: str
    summary: Optional[str] = None
    description: Optional[str] = None
    additional_body_params: Optional[List[Dict[str, Any]]] = None
    pagination: Optional[PaginationConfig] = None
    incremental: Optional[IncrementalConfig] = None
    response_config: Optional[ResponseConfig] = None
    schema_properties: Optional[Dict[str, Any]] = None
    tags: Optional[List[str]] = None
    depends_on: Optional[Dict[str, Any]] = None
    parameters: Optional[List[Dict[str, Any]]] = None


@dataclass(frozen=True)
class CustomIntegrationSpec:
    """
    Especificação customizada de integração.
    
    Representa o formato de saída completo com todas as configurações
    necessárias para sincronização e integração com APIs externas.
    """
    integration_name: str
    display_name: str
    description: str
    categories: List[str]
    auth_config: AuthConfig
    base_url: str
    docs_url: Optional[str] = None
    request_limits: Optional[Dict[str, int]] = None
    ignore_errors: Optional[Dict[str, str]] = None
    syncs: Dict[str, Dict[str, EndpointSync]] = field(default_factory=dict)
    components: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Converte a entidade para dicionário no formato customizado."""
        result = {
            self.integration_name: {
                "display_name": self.display_name,
                "description": self.description,
                "categories": self.categories,
                "auth_mode": self.auth_config.mode.value,
            }
        }
        
        # Adiciona configurações de auth específicas
        integration = result[self.integration_name]
        
        if self.auth_config.auth_params:
            integration["auth_params"] = self.auth_config.auth_params
        
        if self.auth_config.auth_in:
            integration["auth_in"] = self.auth_config.auth_in
            
        if self.auth_config.mode == AuthMode.OAUTH2:
            if self.auth_config.authorization_url:
                integration["authorization_url"] = self.auth_config.authorization_url
            if self.auth_config.token_url:
                integration["token_url"] = self.auth_config.token_url
            if self.auth_config.scope_separator:
                integration["scope_separator"] = self.auth_config.scope_separator
            if self.auth_config.authorization_params:
                integration["authorization_params"] = self.auth_config.authorization_params
            if self.auth_config.token_params:
                integration["token_params"] = self.auth_config.token_params
            if self.auth_config.refresh_params:
                integration["refresh_params"] = self.auth_config.refresh_params
            if self.auth_config.token_response:
                integration["token_response"] = self.auth_config.token_response
            if self.auth_config.disable_pkce is not None:
                integration["disable_pkce"] = self.auth_config.disable_pkce
        
        # Adiciona proxy
        integration["proxy"] = {"base_url": self.base_url}
        
        if self.docs_url:
            integration["docs"] = self.docs_url
            
        if self.request_limits:
            integration["request_limits"] = self.request_limits
            
        if self.ignore_errors:
            integration["ignore_errors"] = self.ignore_errors
        
        # Adiciona syncs
        if self.syncs:
            integration["syncs"] = self._syncs_to_dict()
            
        # Adiciona components MAS remove schemas e requestBodies (schemas estão em schema_properties de cada endpoint)
        if self.components:
            # Copia components mas remove 'schemas' e 'requestBodies'
            components_filtered = {
                k: v for k, v in self.components.items() 
                if k not in ['schemas', 'requestBodies']
            }
            if components_filtered:  # Só adiciona se tiver algo além de schemas e requestBodies
                integration["components"] = components_filtered
        
        return result
    
    def to_yaml(self) -> str:
        """Converte a entidade para YAML no formato customizado."""
        return yaml.dump(
            self.to_dict(),
            default_flow_style=False,
            allow_unicode=True,
            sort_keys=False
        )
    
    def _syncs_to_dict(self) -> Dict[str, Any]:
        """Converte syncs para dicionário."""
        result = {}
        
        for path, methods in self.syncs.items():
            result[path] = {}
            for method, sync in methods.items():
                result[path][method] = self._endpoint_sync_to_dict(sync)
        
        return result
    
    def _endpoint_sync_to_dict(self, sync: EndpointSync) -> Dict[str, Any]:
        """Converte EndpointSync para dicionário."""
        result = {"name": sync.name}
        
        if sync.summary:
            result["summary"] = sync.summary
        if sync.description:
            result["description"] = sync.description
        if sync.additional_body_params:
            result["additional_body_params"] = sync.additional_body_params
            
        if sync.pagination:
            result["pagination"] = self._pagination_to_dict(sync.pagination)
            
        if sync.incremental:
            result["incremental"] = self._incremental_to_dict(sync.incremental)
            
        if sync.response_config:
            if sync.response_config.response_key:
                result["response_key"] = sync.response_config.response_key
            if sync.response_config.response_type:
                result["response_type"] = sync.response_config.response_type
            if sync.response_config.response_sub_single:
                result["response_sub_single"] = sync.response_config.response_sub_single
            if sync.response_config.pk:
                result["pk"] = sync.response_config.pk
                
        if sync.schema_properties:
            result["schema_properties"] = sync.schema_properties
            
        if sync.tags:
            result["tags"] = sync.tags
            
        if sync.depends_on:
            result["depends_on"] = sync.depends_on
            
        if sync.parameters:
            result["parameters"] = sync.parameters
        
        return result
    
    def _pagination_to_dict(self, pagination: PaginationConfig) -> Dict[str, Any]:
        """Converte PaginationConfig para dicionário."""
        result = {"enabled": pagination.enabled}
        
        if pagination.enabled:
            if pagination.page_param:
                result["page_param"] = pagination.page_param
            if pagination.page_size_param:
                result["page_size_param"] = pagination.page_size_param
            if pagination.default_page_size:
                result["default_page_size"] = pagination.default_page_size
            if pagination.in_location:
                result["in"] = pagination.in_location.value
            if pagination.body_key:
                result["body_key"] = pagination.body_key
        
        return result
    
    def _incremental_to_dict(self, incremental: IncrementalConfig) -> Dict[str, Any]:
        """Converte IncrementalConfig para dicionário."""
        result = {"enabled": incremental.enabled}
        
        if incremental.enabled and incremental.type:
            result["type"] = incremental.type.value
            if incremental.date_format:
                result["date_format"] = incremental.date_format
            if incremental.in_location:
                result["in"] = incremental.in_location.value
            if incremental.body_key:
                result["body_key"] = incremental.body_key
            if incremental.start_date_param:
                result["start_date_param"] = incremental.start_date_param
            if incremental.end_date_param:
                result["end_date_param"] = incremental.end_date_param
            if incremental.start_date_value:
                result["start_date_value"] = incremental.start_date_value
            if incremental.end_date_value:
                result["end_date_value"] = incremental.end_date_value
            if incremental.max_interval_days:
                result["max_interval_days"] = incremental.max_interval_days
            if incremental.cursor_param:
                result["cursor_param"] = incremental.cursor_param
        
        return result

