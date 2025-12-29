"""
Entidade: Contexto de Transformação

Carrega todas as informações necessárias para realizar
a transformação semântica de OpenAPI para formato customizado.
"""
from dataclasses import dataclass
from typing import Dict, Any, Optional, List


@dataclass(frozen=True)
class TransformationContext:
    """
    Contexto completo para transformação semântica.
    
    Contém a especificação OpenAPI original e metadados
    adicionais fornecidos pelo usuário.
    """
    openapi_spec: Dict[str, Any]
    integration_name: Optional[str] = None
    display_name: Optional[str] = None
    categories: Optional[List[str]] = None
    target_endpoints: Optional[List[str]] = None  # Endpoints específicos para transformar
    include_pagination: bool = True
    include_incremental: bool = True
    detect_primary_keys: bool = True
    
    @property
    def has_oauth2(self) -> bool:
        """Verifica se a API usa OAuth2."""
        if "components" in self.openapi_spec:
            security_schemes = self.openapi_spec.get("components", {}).get("securitySchemes", {})
            return any(
                scheme.get("type") == "oauth2" 
                for scheme in security_schemes.values()
            )
        return False
    
    @property
    def has_api_key(self) -> bool:
        """Verifica se a API usa API Key."""
        if "components" in self.openapi_spec:
            security_schemes = self.openapi_spec.get("components", {}).get("securitySchemes", {})
            return any(
                scheme.get("type") == "apiKey" 
                for scheme in security_schemes.values()
            )
        return False
    
    @property
    def has_bearer(self) -> bool:
        """Verifica se a API usa Bearer token."""
        if "components" in self.openapi_spec:
            security_schemes = self.openapi_spec.get("components", {}).get("securitySchemes", {})
            return any(
                scheme.get("type") == "http" and scheme.get("scheme") == "bearer"
                for scheme in security_schemes.values()
            )
        return False

    @property
    def body_auth_fields(self) -> Optional[tuple]:
        """
        Detecta campos de autenticação no body e retorna os nomes encontrados.
        Retorna tupla (key_field, secret_field) ou None se não encontrar.

        Padrões suportados:
        - app_key/app_secret (Omie, etc)
        - api_key/api_secret
        - apiKey/apiSecret
        - client_id/client_secret
        - username/password
        - access_key/secret_key (AWS style)
        - token/secret
        """
        auth_patterns = [
            ("app_key", "app_secret"),
            ("api_key", "api_secret"),
            ("apiKey", "apiSecret"),
            ("client_id", "client_secret"),
            ("username", "password"),
            ("access_key", "secret_key"),
            ("token", "secret"),
        ]

        # Verificar alguns paths para encontrar padrões de auth no body
        for path, path_item in list(self.paths.items())[:5]:  # Limitar a 5 paths
            for method in ["post", "put", "patch"]:
                if method not in path_item:
                    continue

                operation = path_item[method]
                request_body = operation.get("requestBody", {})
                content = request_body.get("content", {})

                for content_type, content_def in content.items():
                    schema = content_def.get("schema", {})
                    properties = schema.get("properties", {})
                    prop_names = set(properties.keys())

                    # Verificar se há padrões de autenticação
                    for key_field, secret_field in auth_patterns:
                        if key_field in prop_names and secret_field in prop_names:
                            return (key_field, secret_field)

        return None

    @property
    def has_body_auth(self) -> bool:
        """
        Verifica se a API usa autenticação via body.
        Wrapper para body_auth_fields que retorna boolean.
        """
        return self.body_auth_fields is not None

    @property
    def sample_request_body(self) -> Optional[Dict[str, Any]]:
        """
        Retorna um sample de requestBody para análise de auth.
        Útil para detectar padrões de autenticação no body.
        """
        for path, path_item in list(self.paths.items())[:3]:
            for method in ["post", "put"]:
                if method not in path_item:
                    continue

                operation = path_item[method]
                request_body = operation.get("requestBody", {})
                content = request_body.get("content", {})

                for content_type, content_def in content.items():
                    schema = content_def.get("schema", {})
                    if schema.get("properties"):
                        return {
                            "path": path,
                            "method": method,
                            "schema": schema
                        }

        return None
    
    @property
    def base_url(self) -> Optional[str]:
        """Extrai a base URL dos servers."""
        servers = self.openapi_spec.get("servers", [])
        if servers and len(servers) > 0:
            return servers[0].get("url")
        return None
    
    @property
    def api_title(self) -> str:
        """Retorna o título da API."""
        return self.openapi_spec.get("info", {}).get("title", "Unknown API")
    
    @property
    def api_description(self) -> str:
        """Retorna a descrição da API."""
        return self.openapi_spec.get("info", {}).get("description", "")
    
    @property
    def version(self) -> str:
        """Retorna a versão da especificação OpenAPI."""
        return self.openapi_spec.get("openapi", self.openapi_spec.get("swagger", "3.0.0"))
    
    @property
    def api_version(self) -> str:
        """Retorna a versão da API (info.version)."""
        return self.openapi_spec.get("info", {}).get("version", "1.0.0")
    
    @property
    def paths(self) -> Dict[str, Any]:
        """Retorna todos os paths da API."""
        return self.openapi_spec.get("paths", {})
    
    @property
    def components(self) -> Dict[str, Any]:
        """Retorna os components da API."""
        return self.openapi_spec.get("components", {})
    
    @property
    def security_schemes(self) -> Dict[str, Any]:
        """Retorna os security schemes."""
        return self.components.get("securitySchemes", {})
    
    def get_path_methods(self, path: str) -> List[str]:
        """Retorna os métodos HTTP disponíveis para um path."""
        path_item = self.paths.get(path, {})
        return [
            method for method in ["get", "post", "put", "patch", "delete", "options", "head"]
            if method in path_item
        ]
    
    def get_operation(self, path: str, method: str) -> Optional[Dict[str, Any]]:
        """Retorna a operation de um endpoint específico."""
        return self.paths.get(path, {}).get(method)
    
    def get_schema(self, ref: str) -> Optional[Dict[str, Any]]:
        """
        Resolve uma referência de schema.
        Exemplo: #/components/schemas/User -> retorna o schema User
        """
        if not ref.startswith("#/"):
            return None
        
        parts = ref[2:].split("/")
        current = self.openapi_spec
        
        for part in parts:
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return None
        
        return current if isinstance(current, dict) else None

