"""
Integration Parsers Module

Parsers para validação e estruturação de inputs/outputs do pipeline.
"""

from app.integration.parsers.base import (
    BaseInputParser,
    BaseOutputParser,
    ParseResult,
)
from app.integration.parsers.identification import (
    IdentificationInput,
    IdentificationOutput,
    IdentificationInputParser,
)
from app.integration.parsers.extraction import (
    ExtractionOutput,
    ExtractedField,
    ExtractionOutputParser,
)
from app.integration.parsers.clarification import (
    ClarificationInput,
    ClarificationOutput,
    ClarificationInputParser,
)
from app.integration.parsers.endpoints import (
    EndpointOutput,
    EndpointsOutput,
    EndpointOutputParser,
    PaginationConfig,
    IncrementalConfig,
)

__all__ = [
    # Base
    "BaseInputParser",
    "BaseOutputParser",
    "ParseResult",
    # Identification
    "IdentificationInput",
    "IdentificationOutput",
    "IdentificationInputParser",
    # Extraction
    "ExtractionOutput",
    "ExtractedField",
    "ExtractionOutputParser",
    # Clarification
    "ClarificationInput",
    "ClarificationOutput",
    "ClarificationInputParser",
    # Endpoints
    "EndpointOutput",
    "EndpointsOutput",
    "EndpointOutputParser",
    "PaginationConfig",
    "IncrementalConfig",
]
