"""
Base Parser Classes

Classes base para parsers de input e output.
"""

import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Any, Generic, Optional, TypeVar

from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class ParseResult(BaseModel, Generic[T]):
    """Resultado do parsing."""

    success: bool
    data: Optional[T] = None
    errors: list[str] = []
    raw_input: Any = None

    class Config:
        arbitrary_types_allowed = True


class BaseInputParser(ABC, Generic[T]):
    """
    Parser base para inputs do usuário.

    Valida e normaliza dados de entrada antes do processamento.
    """

    model: type[T]

    def parse(self, raw_input: Any) -> ParseResult[T]:
        """
        Parseia e valida input.

        Args:
            raw_input: Dados brutos de entrada

        Returns:
            ParseResult com dados validados ou erros
        """
        try:
            if isinstance(raw_input, dict):
                data = self.model(**raw_input)
            elif isinstance(raw_input, str):
                data = self._parse_string(raw_input)
            elif isinstance(raw_input, self.model):
                data = raw_input
            else:
                data = self.model.model_validate(raw_input)

            return ParseResult(success=True, data=data, raw_input=raw_input)

        except ValidationError as e:
            errors = [f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()]
            logger.warning(f"Validation error: {errors}")
            return ParseResult(success=False, errors=errors, raw_input=raw_input)

        except Exception as e:
            logger.error(f"Parse error: {str(e)}")
            return ParseResult(success=False, errors=[str(e)], raw_input=raw_input)

    def _parse_string(self, text: str) -> T:
        """
        Parseia string livre para o modelo.

        Override em subclasses para parsing específico.
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} não suporta parsing de string"
        )


class BaseOutputParser(ABC, Generic[T]):
    """
    Parser base para outputs do LLM.

    Extrai dados estruturados das respostas do LLM.
    """

    output_model: type[T]

    def get_format_instructions(self) -> str:
        """
        Retorna instruções de formato para o LLM.

        Returns:
            String com instruções de formato JSON
        """
        schema = self.output_model.model_json_schema()

        # Simplificar schema para o prompt
        simplified = self._simplify_schema(schema)

        return f"""
Responda APENAS com JSON válido no seguinte formato:

```json
{json.dumps(simplified, indent=2, ensure_ascii=False)}
```

IMPORTANTE:
- Retorne APENAS o JSON, sem texto adicional
- Todos os campos devem seguir os tipos especificados
- Use null para campos não encontrados
"""

    def parse(self, llm_output: str) -> ParseResult[T]:
        """
        Parseia output do LLM.

        Args:
            llm_output: Texto de resposta do LLM

        Returns:
            ParseResult com dados estruturados
        """
        try:
            # Extrair JSON do output
            json_str = self._extract_json(llm_output)
            data = json.loads(json_str)
            parsed = self.output_model(**data)

            return ParseResult(success=True, data=parsed, raw_input=llm_output)

        except json.JSONDecodeError as e:
            logger.warning(f"JSON decode error: {e}")
            return ParseResult(
                success=False,
                errors=[f"JSON inválido: {str(e)}"],
                raw_input=llm_output
            )

        except ValidationError as e:
            errors = [f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()]
            return ParseResult(
                success=False,
                errors=errors,
                raw_input=llm_output
            )

    def _extract_json(self, text: str) -> str:
        """Extrai JSON de texto (pode estar em code block)."""
        # Tentar extrair de code block
        match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', text)
        if match:
            return match.group(1).strip()

        # Tentar encontrar objeto JSON
        match = re.search(r'\{[\s\S]*\}', text)
        if match:
            return match.group(0)

        # Tentar encontrar array JSON
        match = re.search(r'\[[\s\S]*\]', text)
        if match:
            return match.group(0)

        return text.strip()

    def _simplify_schema(self, schema: dict) -> dict:
        """Simplifica schema para exemplo no prompt."""
        if "properties" not in schema:
            return schema

        example = {}
        for prop, prop_schema in schema.get("properties", {}).items():
            prop_type = prop_schema.get("type", "string")

            if prop_type == "string":
                example[prop] = f"<{prop}>"
            elif prop_type == "integer":
                example[prop] = 0
            elif prop_type == "number":
                example[prop] = 0.0
            elif prop_type == "boolean":
                example[prop] = True
            elif prop_type == "array":
                example[prop] = []
            elif prop_type == "object":
                example[prop] = {}
            else:
                example[prop] = None

        return example
