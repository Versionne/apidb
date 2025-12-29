"""
Exceções Customizadas

Hierarquia de exceções do domínio.
"""


class VerssionePlatformException(Exception):
    """Exceção base da plataforma."""
    pass


# OpenAPI Import Exceptions
class OpenAPIImportException(VerssionePlatformException):
    """Base para erros de importação OpenAPI."""
    pass


class InvalidOpenAPISpecException(OpenAPIImportException):
    """Especificação OpenAPI inválida."""
    
    def __init__(self, message: str = "Invalid OpenAPI specification"):
        self.message = message
        super().__init__(self.message)


class OpenAPINotFoundException(OpenAPIImportException):
    """OpenAPI não encontrado."""
    
    def __init__(self, url: str):
        self.url = url
        self.message = f"OpenAPI specification not found at: {url}"
        super().__init__(self.message)


class OpenAPIFetchException(OpenAPIImportException):
    """Erro ao buscar OpenAPI."""
    
    def __init__(self, url: str, reason: str):
        self.url = url
        self.reason = reason
        self.message = f"Failed to fetch OpenAPI from {url}: {reason}"
        super().__init__(self.message)


class OpenAPIParseException(OpenAPIImportException):
    """Erro ao parsear OpenAPI."""
    
    def __init__(self, reason: str):
        self.reason = reason
        self.message = f"Failed to parse OpenAPI: {reason}"
        super().__init__(self.message)


# Transformation Exceptions
class TransformationException(VerssionePlatformException):
    """Base para erros de transformação."""
    pass


class LLMProviderException(TransformationException):
    """Erro no provedor LLM."""
    
    def __init__(self, provider: str, reason: str):
        self.provider = provider
        self.reason = reason
        self.message = f"LLM provider {provider} error: {reason}"
        super().__init__(self.message)


class TransformationFailedException(TransformationException):
    """Falha na transformação semântica."""
    
    def __init__(self, reason: str):
        self.reason = reason
        self.message = f"Transformation failed: {reason}"
        super().__init__(self.message)

