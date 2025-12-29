"""
Domain Entity: OpenAPI Specification

Entidade de domínio representando uma especificação OpenAPI.
DDD: Entity com identidade e lógica de domínio.
"""
from dataclasses import dataclass
from typing import Dict, Any, Optional


@dataclass(frozen=True)
class OpenAPISpec:
    """
    Entidade OpenAPI Specification (DDD Entity).
    
    Representa uma especificação OpenAPI válida no domínio.
    Imutável para garantir consistência.
    """
    raw_data: Dict[str, Any]
    version: str
    title: str
    base_url: Optional[str] = None

    def __post_init__(self):
        """Validações de invariantes do domínio."""
        if not self.raw_data:
            raise ValueError("OpenAPI specification cannot be empty")
        
        if not self.version:
            raise ValueError("OpenAPI version is required")
        
        if not self.title:
            raise ValueError("API title is required")

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "OpenAPISpec":
        """
        Factory method para criar instância a partir de dicionário.
        
        Args:
            data: Dicionário com especificação OpenAPI
            
        Returns:
            OpenAPISpec: Entidade válida
        """
        if not data:
            raise ValueError("Cannot create OpenAPISpec from empty data")
        
        openapi_version = data.get("openapi", data.get("swagger", "unknown"))
        info = data.get("info", {})
        title = info.get("title", "Untitled API")
        
        servers = data.get("servers", [])
        base_url = servers[0].get("url") if servers else None
        
        return cls(
            raw_data=data,
            version=openapi_version,
            title=title,
            base_url=base_url
        )

    def to_dict(self) -> Dict[str, Any]:
        """Converte a entidade de volta para dicionário."""
        return self.raw_data

    def is_openapi_v3(self) -> bool:
        """Verifica se é OpenAPI 3.x."""
        return self.version.startswith("3.")

    def is_swagger_v2(self) -> bool:
        """Verifica se é Swagger 2.0."""
        return self.version.startswith("2.")

    def has_servers(self) -> bool:
        """Verifica se tem servidores configurados."""
        return bool(self.base_url)

