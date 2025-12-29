"""
PDF Parser - Extração de texto de arquivos PDF
"""

from pathlib import Path
from typing import List, Optional
import io

from .base_parser import BaseParser, ParsedDocument, ParsedChunk


class PdfParser(BaseParser):
    """Parser para arquivos PDF"""

    @property
    def supported_extensions(self) -> List[str]:
        return [".pdf"]

    @property
    def supported_mime_types(self) -> List[str]:
        return ["application/pdf"]

    async def parse(
        self,
        file_path: Path,
        file_content: Optional[bytes] = None
    ) -> ParsedDocument:
        """
        Extrai texto de arquivo PDF.

        Args:
            file_path: Caminho do arquivo
            file_content: Conteúdo em bytes (opcional)

        Returns:
            ParsedDocument com texto extraído
        """
        try:
            from pypdf import PdfReader

            # Lê o conteúdo se não foi fornecido
            if file_content is None:
                with open(file_path, "rb") as f:
                    file_content = f.read()

            file_size = len(file_content)
            content_hash = self._calculate_hash(file_content)

            # Cria reader a partir do conteúdo
            pdf_stream = io.BytesIO(file_content)
            reader = PdfReader(pdf_stream)

            # Extrai texto de cada página
            all_text = []
            chunks = []
            chunk_index = 0

            for page_num, page in enumerate(reader.pages, start=1):
                page_text = page.extract_text() or ""
                page_text = page_text.strip()

                if page_text:
                    all_text.append(page_text)

                    # Cria chunks por página
                    page_chunks = self._create_chunks(page_text, {
                        "source": str(file_path),
                        "parser": "pdf",
                        "page": page_num
                    })

                    # Ajusta índice e adiciona número da página
                    for chunk in page_chunks:
                        chunk.chunk_index = chunk_index
                        chunk.page_number = page_num
                        chunks.append(chunk)
                        chunk_index += 1

            full_text = "\n\n".join(all_text)

            # Metadados do PDF
            metadata = {}
            if reader.metadata:
                if reader.metadata.title:
                    metadata["title"] = reader.metadata.title
                if reader.metadata.author:
                    metadata["author"] = reader.metadata.author
                if reader.metadata.subject:
                    metadata["subject"] = reader.metadata.subject
                if reader.metadata.creator:
                    metadata["creator"] = reader.metadata.creator

            return ParsedDocument(
                file_name=file_path.name,
                file_type="application/pdf",
                file_size=file_size,
                content_hash=content_hash,
                full_text=full_text,
                chunks=chunks,
                metadata=metadata,
                total_pages=len(reader.pages),
                total_chars=len(full_text),
                total_words=self._count_words(full_text)
            )

        except Exception as e:
            return self._create_error_document(
                file_name=file_path.name if file_path else "unknown",
                file_type="application/pdf",
                file_size=len(file_content) if file_content else 0,
                error_message=f"Erro ao processar PDF: {str(e)}"
            )
