"""
File Parsers - Entrega 4
Suporte multi-formato para extração de texto de documentos
"""

from .base_parser import BaseParser, ParsedDocument, ParsedChunk
from .txt_parser import TxtParser
from .pdf_parser import PdfParser
from .docx_parser import DocxParser
from .pptx_parser import PptxParser
from .spreadsheet_parser import SpreadsheetParser
from .parser_factory import ParserFactory, get_parser_for_file

__all__ = [
    "BaseParser",
    "ParsedDocument",
    "ParsedChunk",
    "TxtParser",
    "PdfParser",
    "DocxParser",
    "PptxParser",
    "SpreadsheetParser",
    "ParserFactory",
    "get_parser_for_file",
]
