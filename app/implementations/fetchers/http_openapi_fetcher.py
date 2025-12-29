"""
HTTP OpenAPI Fetcher (Implementation)

Implementação concreta do fetcher usando HTTP.
"""
import httpx
import yaml
from typing import Dict, Any

from app.interfaces.openapi_fetcher import IOpenAPIFetcher
from app.domains.openapi_spec import OpenAPISpec
from app.commons.exceptions.base_exceptions import (
    OpenAPIFetchException,
    OpenAPINotFoundException,
    InvalidOpenAPISpecException,
    OpenAPIParseException
)
from app.configs.constants import COMMON_OPENAPI_ENDPOINTS


class HTTPOpenAPIFetcher(IOpenAPIFetcher):
    """
    Implementação HTTP do fetcher.
    
    Repository Pattern: busca OpenAPI via HTTP
    """
    
    def __init__(self, timeout: int = 30):
        self._timeout = timeout

    async def fetch_from_url(self, url: str) -> OpenAPISpec:
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.get(url)
                response.raise_for_status()
                data = self._parse_response(response, url)
            return self._validate_and_create_spec(data, url)
        except httpx.HTTPError as e:
            raise OpenAPIFetchException(url, str(e))
        except Exception as e:
            raise OpenAPIFetchException(url, f"Unexpected error: {str(e)}")

    async def fetch_from_domain(self, domain: str) -> OpenAPISpec:
        domain = domain.rstrip("/")
        errors = []
        
        for endpoint in COMMON_OPENAPI_ENDPOINTS:
            url = f"{domain}{endpoint}"
            try:
                return await self.fetch_from_url(url)
            except OpenAPIFetchException as e:
                errors.append(f"{endpoint}: {e.reason}")
                continue
        
        raise OpenAPINotFoundException(domain)

    def parse_from_dict(self, data: Dict[str, Any]) -> OpenAPISpec:
        return self._validate_and_create_spec(data, "JSON fornecido")

    def _parse_response(self, response: httpx.Response, url: str) -> Dict[str, Any]:
        """Parse JSON ou YAML automaticamente."""
        content_type = response.headers.get("content-type", "").lower()
        is_yaml = url.endswith((".yaml", ".yml")) or "yaml" in content_type
        
        if is_yaml:
            try:
                return yaml.safe_load(response.text)
            except yaml.YAMLError as e:
                raise OpenAPIParseException(f"YAML parse error: {str(e)}")
        
        try:
            return response.json()
        except Exception:
            try:
                return yaml.safe_load(response.text)
            except yaml.YAMLError as e:
                raise OpenAPIParseException(f"Failed to parse: {str(e)}")

    def _validate_and_create_spec(self, data: Dict[str, Any], source: str) -> OpenAPISpec:
        """Valida e cria OpenAPISpec."""
        if not isinstance(data, dict):
            raise InvalidOpenAPISpecException(f"Invalid format from {source}")
        
        if "openapi" not in data and "swagger" not in data:
            raise InvalidOpenAPISpecException(f"Missing 'openapi' or 'swagger' field in {source}")
        
        if "info" not in data:
            raise InvalidOpenAPISpecException(f"Missing 'info' field in {source}")
        
        try:
            return OpenAPISpec.from_dict(data)
        except ValueError as e:
            raise InvalidOpenAPISpecException(str(e))

