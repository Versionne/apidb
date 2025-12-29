"""
DOCX Parser - Extração de texto de arquivos Word
"""

from pathlib import Path
from typing import List, Optional
import io

from .base_parser import BaseParser, ParsedDocument, ParsedChunk


class DocxParser(BaseParser):
    """Parser para arquivos Microsoft Word (.docx)"""

    @property
    def supported_extensions(self) -> List[str]:
        return [".docx"]

    @property
    def supported_mime_types(self) -> List[str]:
        return [
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ]

    async def parse(
        self,
        file_path: Path,
        file_content: Optional[bytes] = None
    ) -> ParsedDocument:
        """
        Extrai texto de arquivo DOCX.

        Args:
            file_path: Caminho do arquivo
            file_content: Conteúdo em bytes (opcional)

        Returns:
            ParsedDocument com texto extraído
        """
        try:
            from docx import Document

            # Lê o conteúdo se não foi fornecido
            if file_content is None:
                with open(file_path, "rb") as f:
                    file_content = f.read()

            file_size = len(file_content)
            content_hash = self._calculate_hash(file_content)

            # Cria documento a partir do conteúdo
            doc_stream = io.BytesIO(file_content)
            doc = Document(doc_stream)

            # Extrai texto dos parágrafos
            paragraphs = []
            for para in doc.paragraphs:
                text = para.text.strip()
                if text:
                    paragraphs.append(text)

            # Extrai texto das tabelas
            for table in doc.tables:
                for row in table.rows:
                    row_text = []
                    for cell in row.cells:
                        cell_text = cell.text.strip()
                        if cell_text:
                            row_text.append(cell_text)
                    if row_text:
                        paragraphs.append(" | ".join(row_text))

            full_text = "\n\n".join(paragraphs)

            # Cria chunks
            chunks = self._create_chunks(full_text, {
                "source": str(file_path),
                "parser": "docx"
            })

            # Metadados do documento
            metadata = {}
            if doc.core_properties:
                if doc.core_properties.title:
                    metadata["title"] = doc.core_properties.title
                if doc.core_properties.author:
                    metadata["author"] = doc.core_properties.author
                if doc.core_properties.subject:
                    metadata["subject"] = doc.core_properties.subject
                if doc.core_properties.keywords:
                    metadata["keywords"] = doc.core_properties.keywords

            return ParsedDocument(
                file_name=file_path.name,
                file_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                file_size=file_size,
                content_hash=content_hash,
                full_text=full_text,
                chunks=chunks,
                metadata=metadata,
                total_chars=len(full_text),
                total_words=self._count_words(full_text)
            )

        except Exception as e:
            return self._create_error_document(
                file_name=file_path.name if file_path else "unknown",
                file_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                file_size=len(file_content) if file_content else 0,
                error_message=f"Erro ao processar DOCX: {str(e)}"
            )
