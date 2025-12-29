"""
Identification Parser

Parser para a etapa de identificação da integração.
"""

import re
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.integration.parsers.base import BaseInputParser, ParseResult


class IdentificationInput(BaseModel):
    """Input da etapa de identificação."""

    display_name: str = Field(..., min_length=2, max_length=100)
    description: str = Field(..., min_length=10, max_length=500)
    logo_url: Optional[str] = None

    @field_validator('display_name')
    @classmethod
    def clean_display_name(cls, v: str) -> str:
        """Limpa e formata o nome."""
        return v.strip().title()

    @field_validator('description')
    @classmethod
    def clean_description(cls, v: str) -> str:
        """Limpa a descrição."""
        return v.strip()

    @field_validator('logo_url')
    @classmethod
    def validate_logo_url(cls, v: Optional[str]) -> Optional[str]:
        """Valida URL do logo."""
        if v is None or v.strip() == "":
            return None

        v = v.strip()

        if not v.startswith(('http://', 'https://')):
            raise ValueError('Logo URL deve começar com http:// ou https://')

        valid_extensions = ('.png', '.svg', '.jpg', '.jpeg', '.webp')
        if not any(v.lower().endswith(ext) for ext in valid_extensions):
            raise ValueError(f'Logo deve ser um dos formatos: {", ".join(valid_extensions)}')

        return v


class IdentificationOutput(BaseModel):
    """Output da etapa de identificação."""

    display_name: str
    description: str
    logo_url: Optional[str] = None
    slug: str

    @classmethod
    def from_input(cls, input_data: IdentificationInput) -> "IdentificationOutput":
        """Cria output a partir do input, gerando slug."""
        slug = cls._generate_slug(input_data.display_name)

        return cls(
            display_name=input_data.display_name,
            description=input_data.description,
            logo_url=input_data.logo_url,
            slug=slug
        )

    @staticmethod
    def _generate_slug(name: str) -> str:
        """Gera slug a partir do nome."""
        # Converter para lowercase
        slug = name.lower()

        # Remover acentos
        replacements = {
            'á': 'a', 'à': 'a', 'ã': 'a', 'â': 'a', 'ä': 'a',
            'é': 'e', 'è': 'e', 'ê': 'e', 'ë': 'e',
            'í': 'i', 'ì': 'i', 'î': 'i', 'ï': 'i',
            'ó': 'o', 'ò': 'o', 'õ': 'o', 'ô': 'o', 'ö': 'o',
            'ú': 'u', 'ù': 'u', 'û': 'u', 'ü': 'u',
            'ç': 'c', 'ñ': 'n',
        }
        for old, new in replacements.items():
            slug = slug.replace(old, new)

        # Substituir caracteres especiais por hífen
        slug = re.sub(r'[^a-z0-9]+', '-', slug)

        # Remover hífens no início e fim
        slug = slug.strip('-')

        # Remover hífens duplicados
        slug = re.sub(r'-+', '-', slug)

        return slug


class IdentificationInputParser(BaseInputParser[IdentificationInput]):
    """Parser para input de identificação."""

    model = IdentificationInput

    def _parse_string(self, text: str) -> IdentificationInput:
        """
        Não esperamos string livre nesta etapa.
        A identificação deve vir como campos estruturados.
        """
        raise ValueError(
            "Identificação requer campos estruturados: display_name, description"
        )

    def parse_and_output(self, raw_input: dict) -> tuple[bool, Optional[IdentificationOutput], list[str]]:
        """
        Parseia input e gera output completo.

        Returns:
            Tupla (success, output, errors)
        """
        result = self.parse(raw_input)

        if not result.success:
            return False, None, result.errors

        output = IdentificationOutput.from_input(result.data)
        return True, output, []
