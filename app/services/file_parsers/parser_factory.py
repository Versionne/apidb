"""
Parser Factory - Seleção automática de parser baseado no tipo de arquivo
"""

from pathlib import Path
from typing import Optional, Dict, Type

from .base_parser import BaseParser, ParsedDocument
from .txt_parser import TxtParser
from .pdf_parser import PdfParser
from .docx_parser import DocxParser
from .pptx_parser import PptxParser
from .spreadsheet_parser import SpreadsheetParser


class ParserFactory:
    """Factory para selecionar o parser correto baseado no tipo de arquivo"""

    # Mapeamento de extensões para parsers
    _extension_map: Dict[str, Type[BaseParser]] = {
        # Text
        ".txt": TxtParser,
        ".md": TxtParser,
        ".log": TxtParser,
        ".text": TxtParser,
        ".rst": TxtParser,
        # PDF
        ".pdf": PdfParser,
        # Word
        ".docx": DocxParser,
        # PowerPoint
        ".pptx": PptxParser,
        # Spreadsheets
        ".csv": SpreadsheetParser,
        ".xlsx": SpreadsheetParser,
        ".xls": SpreadsheetParser,
    }

    # Mapeamento de MIME types para parsers
    _mime_map: Dict[str, Type[BaseParser]] = {
        # Text
        "text/plain": TxtParser,
        "text/markdown": TxtParser,
        "text/x-log": TxtParser,
        # PDF
        "application/pdf": PdfParser,
        # Word
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document": DocxParser,
        # PowerPoint
        "application/vnd.openxmlformats-officedocument.presentationml.presentation": PptxParser,
        # Spreadsheets
        "text/csv": SpreadsheetParser,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": SpreadsheetParser,
        "application/vnd.ms-excel": SpreadsheetParser,
    }

    @classmethod
    def get_parser(
        cls,
        file_path: Optional[Path] = None,
        mime_type: Optional[str] = None,
        chunk_size: int = 1000,
        chunk_overlap: int = 200
    ) -> Optional[BaseParser]:
        """
        Retorna o parser apropriado para o arquivo.

        Args:
            file_path: Caminho do arquivo (usa extensão)
            mime_type: MIME type do arquivo
            chunk_size: Tamanho do chunk para RAG
            chunk_overlap: Overlap entre chunks

        Returns:
            Instância do parser ou None se não suportado
        """
        parser_class = None

        # Tenta primeiro pelo MIME type
        if mime_type:
            parser_class = cls._mime_map.get(mime_type.lower())

        # Fallback para extensão do arquivo
        if parser_class is None and file_path:
            extension = file_path.suffix.lower()
            parser_class = cls._extension_map.get(extension)

        if parser_class:
            return parser_class(chunk_size=chunk_size, chunk_overlap=chunk_overlap)

        return None

    @classmethod
    def is_supported(
        cls,
        file_path: Optional[Path] = None,
        mime_type: Optional[str] = None
    ) -> bool:
        """
        Verifica se o tipo de arquivo é suportado.

        Args:
            file_path: Caminho do arquivo
            mime_type: MIME type do arquivo

        Returns:
            True se suportado, False caso contrário
        """
        if mime_type and mime_type.lower() in cls._mime_map:
            return True

        if file_path and file_path.suffix.lower() in cls._extension_map:
            return True

        return False

    @classmethod
    def get_supported_extensions(cls) -> list:
        """Retorna lista de extensões suportadas"""
        return list(cls._extension_map.keys())

    @classmethod
    def get_supported_mime_types(cls) -> list:
        """Retorna lista de MIME types suportados"""
        return list(cls._mime_map.keys())


async def get_parser_for_file(
    file_path: Path,
    file_content: Optional[bytes] = None,
    mime_type: Optional[str] = None,
    chunk_size: int = 1000,
    chunk_overlap: int = 200
) -> Optional[ParsedDocument]:
    """
    Função de conveniência para parsear um arquivo.

    Args:
        file_path: Caminho do arquivo
        file_content: Conteúdo do arquivo em bytes (opcional)
        mime_type: MIME type do arquivo (opcional)
        chunk_size: Tamanho do chunk para RAG
        chunk_overlap: Overlap entre chunks

    Returns:
        ParsedDocument ou None se tipo não suportado
    """
    parser = ParserFactory.get_parser(
        file_path=file_path,
        mime_type=mime_type,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap
    )

    if parser is None:
        return None

    return await parser.parse(file_path, file_content)
