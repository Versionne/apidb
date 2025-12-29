"""
Spreadsheet Parser - Extração de texto de arquivos CSV e Excel
"""

from pathlib import Path
from typing import List, Optional
import io

from .base_parser import BaseParser, ParsedDocument, ParsedChunk


class SpreadsheetParser(BaseParser):
    """Parser para arquivos CSV e Excel (.csv, .xlsx, .xls)"""

    @property
    def supported_extensions(self) -> List[str]:
        return [".csv", ".xlsx", ".xls"]

    @property
    def supported_mime_types(self) -> List[str]:
        return [
            "text/csv",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/vnd.ms-excel"
        ]

    async def parse(
        self,
        file_path: Path,
        file_content: Optional[bytes] = None
    ) -> ParsedDocument:
        """
        Extrai texto de arquivo CSV ou Excel.

        Args:
            file_path: Caminho do arquivo
            file_content: Conteúdo em bytes (opcional)

        Returns:
            ParsedDocument com texto extraído
        """
        try:
            import pandas as pd

            # Lê o conteúdo se não foi fornecido
            if file_content is None:
                with open(file_path, "rb") as f:
                    file_content = f.read()

            file_size = len(file_content)
            content_hash = self._calculate_hash(file_content)

            # Determina o tipo de arquivo
            extension = file_path.suffix.lower()
            file_stream = io.BytesIO(file_content)

            all_text = []
            chunks = []
            chunk_index = 0
            total_sheets = 1
            metadata = {}

            if extension == ".csv":
                # Lê CSV
                df = pd.read_csv(file_stream, encoding="utf-8", on_bad_lines="skip")
                sheet_text = self._dataframe_to_text(df)
                all_text.append(sheet_text)

                # Cria chunks
                sheet_chunks = self._create_chunks(sheet_text, {
                    "source": str(file_path),
                    "parser": "csv"
                })
                for chunk in sheet_chunks:
                    chunk.chunk_index = chunk_index
                    chunks.append(chunk)
                    chunk_index += 1

                metadata = {
                    "rows": len(df),
                    "columns": len(df.columns),
                    "column_names": list(df.columns)
                }

            else:
                # Lê Excel (pode ter múltiplas sheets)
                excel_file = pd.ExcelFile(file_stream)
                total_sheets = len(excel_file.sheet_names)

                for sheet_name in excel_file.sheet_names:
                    df = pd.read_excel(excel_file, sheet_name=sheet_name)
                    sheet_text = f"[Sheet: {sheet_name}]\n{self._dataframe_to_text(df)}"
                    all_text.append(sheet_text)

                    # Cria chunks por sheet
                    sheet_chunks = self._create_chunks(sheet_text, {
                        "source": str(file_path),
                        "parser": "excel",
                        "sheet": sheet_name
                    })
                    for chunk in sheet_chunks:
                        chunk.chunk_index = chunk_index
                        chunk.section_title = sheet_name
                        chunks.append(chunk)
                        chunk_index += 1

                # Metadados do Excel
                first_sheet = pd.read_excel(excel_file, sheet_name=0)
                metadata = {
                    "sheets": excel_file.sheet_names,
                    "total_sheets": total_sheets,
                    "first_sheet_rows": len(first_sheet),
                    "first_sheet_columns": len(first_sheet.columns)
                }

            full_text = "\n\n".join(all_text)

            return ParsedDocument(
                file_name=file_path.name,
                file_type=self._get_mime_type(extension),
                file_size=file_size,
                content_hash=content_hash,
                full_text=full_text,
                chunks=chunks,
                metadata=metadata,
                total_pages=total_sheets,
                total_chars=len(full_text),
                total_words=self._count_words(full_text)
            )

        except Exception as e:
            return self._create_error_document(
                file_name=file_path.name if file_path else "unknown",
                file_type=self._get_mime_type(file_path.suffix.lower() if file_path else ".csv"),
                file_size=len(file_content) if file_content else 0,
                error_message=f"Erro ao processar planilha: {str(e)}"
            )

    def _dataframe_to_text(self, df) -> str:
        """Converte DataFrame para texto legível"""
        if df.empty:
            return ""

        # Converte para texto formatado
        lines = []

        # Header
        header = " | ".join(str(col) for col in df.columns)
        lines.append(header)
        lines.append("-" * len(header))

        # Rows (limita a 1000 linhas para não explodir memória)
        for idx, row in df.head(1000).iterrows():
            row_text = " | ".join(str(val) for val in row.values)
            lines.append(row_text)

        if len(df) > 1000:
            lines.append(f"... ({len(df) - 1000} linhas adicionais)")

        return "\n".join(lines)

    def _get_mime_type(self, extension: str) -> str:
        """Retorna o MIME type baseado na extensão"""
        mime_types = {
            ".csv": "text/csv",
            ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ".xls": "application/vnd.ms-excel"
        }
        return mime_types.get(extension, "application/octet-stream")
