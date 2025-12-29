"""
PPTX Parser - Extração de texto de arquivos PowerPoint
"""

from pathlib import Path
from typing import List, Optional
import io

from .base_parser import BaseParser, ParsedDocument, ParsedChunk


class PptxParser(BaseParser):
    """Parser para arquivos Microsoft PowerPoint (.pptx)"""

    @property
    def supported_extensions(self) -> List[str]:
        return [".pptx"]

    @property
    def supported_mime_types(self) -> List[str]:
        return [
            "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        ]

    async def parse(
        self,
        file_path: Path,
        file_content: Optional[bytes] = None
    ) -> ParsedDocument:
        """
        Extrai texto de arquivo PPTX.

        Args:
            file_path: Caminho do arquivo
            file_content: Conteúdo em bytes (opcional)

        Returns:
            ParsedDocument com texto extraído
        """
        try:
            from pptx import Presentation

            # Lê o conteúdo se não foi fornecido
            if file_content is None:
                with open(file_path, "rb") as f:
                    file_content = f.read()

            file_size = len(file_content)
            content_hash = self._calculate_hash(file_content)

            # Cria apresentação a partir do conteúdo
            pptx_stream = io.BytesIO(file_content)
            prs = Presentation(pptx_stream)

            # Extrai texto de cada slide
            all_text = []
            chunks = []
            chunk_index = 0

            for slide_num, slide in enumerate(prs.slides, start=1):
                slide_texts = []

                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text:
                        text = shape.text.strip()
                        if text:
                            slide_texts.append(text)

                    # Extrai texto de tabelas
                    if shape.has_table:
                        for row in shape.table.rows:
                            row_text = []
                            for cell in row.cells:
                                cell_text = cell.text.strip()
                                if cell_text:
                                    row_text.append(cell_text)
                            if row_text:
                                slide_texts.append(" | ".join(row_text))

                if slide_texts:
                    slide_text = "\n".join(slide_texts)
                    all_text.append(f"[Slide {slide_num}]\n{slide_text}")

                    # Cria chunks por slide
                    slide_chunks = self._create_chunks(slide_text, {
                        "source": str(file_path),
                        "parser": "pptx",
                        "slide": slide_num
                    })

                    for chunk in slide_chunks:
                        chunk.chunk_index = chunk_index
                        chunk.page_number = slide_num
                        chunk.section_title = f"Slide {slide_num}"
                        chunks.append(chunk)
                        chunk_index += 1

            full_text = "\n\n".join(all_text)

            # Metadados
            metadata = {
                "total_slides": len(prs.slides)
            }

            if prs.core_properties:
                if prs.core_properties.title:
                    metadata["title"] = prs.core_properties.title
                if prs.core_properties.author:
                    metadata["author"] = prs.core_properties.author
                if prs.core_properties.subject:
                    metadata["subject"] = prs.core_properties.subject

            return ParsedDocument(
                file_name=file_path.name,
                file_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                file_size=file_size,
                content_hash=content_hash,
                full_text=full_text,
                chunks=chunks,
                metadata=metadata,
                total_pages=len(prs.slides),
                total_chars=len(full_text),
                total_words=self._count_words(full_text)
            )

        except Exception as e:
            return self._create_error_document(
                file_name=file_path.name if file_path else "unknown",
                file_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                file_size=len(file_content) if file_content else 0,
                error_message=f"Erro ao processar PPTX: {str(e)}"
            )
