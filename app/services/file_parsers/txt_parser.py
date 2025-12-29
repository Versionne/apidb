"""
TXT Parser - Extração de texto de arquivos de texto puro
"""

from pathlib import Path
from typing import List, Optional
import chardet

from .base_parser import BaseParser, ParsedDocument


class TxtParser(BaseParser):
    """Parser para arquivos de texto puro (.txt, .md, .log, etc.)"""

    @property
    def supported_extensions(self) -> List[str]:
        return [".txt", ".md", ".log", ".text", ".rst"]

    @property
    def supported_mime_types(self) -> List[str]:
        return [
            "text/plain",
            "text/markdown",
            "text/x-log",
            "text/x-rst"
        ]

    async def parse(
        self,
        file_path: Path,
        file_content: Optional[bytes] = None
    ) -> ParsedDocument:
        """
        Extrai texto de arquivo TXT.

        Args:
            file_path: Caminho do arquivo
            file_content: Conteúdo em bytes (opcional)

        Returns:
            ParsedDocument com texto extraído
        """
        try:
            # Lê o conteúdo se não foi fornecido
            if file_content is None:
                with open(file_path, "rb") as f:
                    file_content = f.read()

            file_size = len(file_content)
            content_hash = self._calculate_hash(file_content)

            # Detecta encoding
            detected = chardet.detect(file_content)
            encoding = detected.get("encoding", "utf-8") or "utf-8"

            # Decodifica o texto
            try:
                text = file_content.decode(encoding)
            except UnicodeDecodeError:
                # Fallback para utf-8 com erros ignorados
                text = file_content.decode("utf-8", errors="ignore")

            # Limpa o texto
            text = text.strip()

            # Cria chunks
            chunks = self._create_chunks(text, {
                "source": str(file_path),
                "parser": "txt"
            })

            return ParsedDocument(
                file_name=file_path.name,
                file_type="text/plain",
                file_size=file_size,
                content_hash=content_hash,
                full_text=text,
                chunks=chunks,
                metadata={
                    "encoding": encoding,
                    "encoding_confidence": detected.get("confidence", 0)
                },
                total_chars=len(text),
                total_words=self._count_words(text)
            )

        except Exception as e:
            return self._create_error_document(
                file_name=file_path.name if file_path else "unknown",
                file_type="text/plain",
                file_size=len(file_content) if file_content else 0,
                error_message=f"Erro ao processar TXT: {str(e)}"
            )
