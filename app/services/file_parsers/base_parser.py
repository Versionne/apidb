"""
Base Parser - Interface abstrata para todos os parsers de arquivo
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from pathlib import Path
import hashlib


@dataclass
class ParsedChunk:
    """Representa um pedaço de texto extraído do documento"""
    content: str
    chunk_index: int
    metadata: Dict[str, Any] = field(default_factory=dict)
    # Metadados opcionais
    page_number: Optional[int] = None
    section_title: Optional[str] = None


@dataclass
class ParsedDocument:
    """Resultado do parsing de um documento"""
    file_name: str
    file_type: str
    file_size: int
    content_hash: str
    # Texto completo
    full_text: str
    # Chunks para RAG
    chunks: List[ParsedChunk]
    # Metadados do documento
    metadata: Dict[str, Any] = field(default_factory=dict)
    # Status
    success: bool = True
    error_message: Optional[str] = None
    # Estatísticas
    total_pages: Optional[int] = None
    total_chars: int = 0
    total_words: int = 0


class BaseParser(ABC):
    """Interface base para todos os parsers de arquivo"""

    # Tamanho padrão do chunk para RAG (em caracteres)
    DEFAULT_CHUNK_SIZE = 1000
    # Overlap entre chunks
    DEFAULT_CHUNK_OVERLAP = 200

    def __init__(
        self,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    @property
    @abstractmethod
    def supported_extensions(self) -> List[str]:
        """Extensões de arquivo suportadas por este parser"""
        pass

    @property
    @abstractmethod
    def supported_mime_types(self) -> List[str]:
        """MIME types suportados por este parser"""
        pass

    @abstractmethod
    async def parse(self, file_path: Path, file_content: Optional[bytes] = None) -> ParsedDocument:
        """
        Extrai texto do arquivo.

        Args:
            file_path: Caminho do arquivo
            file_content: Conteúdo do arquivo em bytes (opcional, para evitar leitura dupla)

        Returns:
            ParsedDocument com texto extraído e chunks
        """
        pass

    def _create_chunks(
        self,
        text: str,
        base_metadata: Optional[Dict[str, Any]] = None
    ) -> List[ParsedChunk]:
        """
        Divide o texto em chunks para indexação no RAG.

        Args:
            text: Texto completo a ser dividido
            base_metadata: Metadados base para todos os chunks

        Returns:
            Lista de ParsedChunk
        """
        if not text or not text.strip():
            return []

        chunks = []
        text = text.strip()

        # Se o texto é menor que o chunk_size, retorna como único chunk
        if len(text) <= self.chunk_size:
            chunks.append(ParsedChunk(
                content=text,
                chunk_index=0,
                metadata=base_metadata or {}
            ))
            return chunks

        # Divide em chunks com overlap
        start = 0
        chunk_index = 0

        while start < len(text):
            end = start + self.chunk_size

            # Tenta não cortar no meio de uma palavra
            if end < len(text):
                # Procura o último espaço antes do limite
                last_space = text.rfind(' ', start, end)
                if last_space > start:
                    end = last_space

            chunk_text = text[start:end].strip()

            if chunk_text:
                chunks.append(ParsedChunk(
                    content=chunk_text,
                    chunk_index=chunk_index,
                    metadata=base_metadata or {}
                ))
                chunk_index += 1

            # Próximo chunk começa com overlap
            start = end - self.chunk_overlap
            if start <= 0 or start >= len(text):
                break

        return chunks

    def _calculate_hash(self, content: bytes) -> str:
        """Calcula hash MD5 do conteúdo do arquivo"""
        return hashlib.md5(content).hexdigest()

    def _count_words(self, text: str) -> int:
        """Conta palavras no texto"""
        return len(text.split())

    def _create_error_document(
        self,
        file_name: str,
        file_type: str,
        file_size: int,
        error_message: str
    ) -> ParsedDocument:
        """Cria documento de erro quando o parsing falha"""
        return ParsedDocument(
            file_name=file_name,
            file_type=file_type,
            file_size=file_size,
            content_hash="",
            full_text="",
            chunks=[],
            success=False,
            error_message=error_message
        )
