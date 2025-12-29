"""
Clarification Parser

Parser para inputs e outputs de clarificação com o usuário.
"""

import re
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field

from app.integration.parsers.base import BaseInputParser


class ClarificationInput(BaseModel):
    """Input do usuário respondendo clarificação."""

    field: str  # Campo sendo clarificado
    user_response: str  # Resposta do usuário
    original_question: str  # Pergunta que foi feita
    suggested_value: Optional[Any] = None  # Valor sugerido (se houver)


class ClarificationOutput(BaseModel):
    """Output após interpretar resposta do usuário."""

    field: str
    value: Any
    confidence: float = Field(..., ge=0.0, le=1.0)
    understood: bool = True
    needs_followup: bool = False
    followup_question: Optional[str] = None


class ClarificationInputParser(BaseInputParser[ClarificationInput]):
    """Parser para respostas de clarificação."""

    model = ClarificationInput

    # Mapeamentos comuns para respostas diretas
    COMMON_MAPPINGS: Dict[str, Dict[str, str]] = {
        "auth_mode": {
            # Números
            "1": "API_KEY",
            "2": "OAUTH2",
            "3": "BEARER",
            "4": "BASIC_AUTH",
            "5": "NONE",
            # Textos em português
            "api key": "API_KEY",
            "apikey": "API_KEY",
            "api-key": "API_KEY",
            "chave": "API_KEY",
            "chave de api": "API_KEY",
            "oauth": "OAUTH2",
            "oauth2": "OAUTH2",
            "oauth 2": "OAUTH2",
            "bearer": "BEARER",
            "token": "BEARER",
            "jwt": "BEARER",
            "bearer token": "BEARER",
            "basic": "BASIC_AUTH",
            "basic auth": "BASIC_AUTH",
            "basica": "BASIC_AUTH",
            "nenhuma": "NONE",
            "nenhum": "NONE",
            "não": "NONE",
            "nao": "NONE",
            "none": "NONE",
            "sem": "NONE",
            "sem autenticação": "NONE",
            "publica": "NONE",
            "pública": "NONE",
        },
        "auth_in": {
            "1": "header",
            "2": "query",
            "3": "body",
            "header": "header",
            "cabeçalho": "header",
            "cabecalho": "header",
            "query": "query",
            "url": "query",
            "parametro": "query",
            "parâmetro": "query",
            "body": "body",
            "corpo": "body",
        }
    }

    # Confirmações genéricas
    CONFIRMATIONS = {
        "sim", "yes", "s", "y", "ok", "correto", "certo",
        "isso", "exato", "exatamente", "confirmo", "confirmado",
        "pode ser", "tá certo", "ta certo", "está certo"
    }

    # Negações
    NEGATIONS = {
        "não", "nao", "no", "n", "errado", "incorreto",
        "não é", "nao e", "diferente", "outro"
    }

    def parse_response(self, input_data: ClarificationInput) -> ClarificationOutput:
        """
        Interpreta a resposta do usuário.

        Tenta mapeamento direto antes de usar LLM.
        """
        field = input_data.field
        response = input_data.user_response.strip()
        response_lower = response.lower()

        # 1. Tentar mapeamento direto
        if field in self.COMMON_MAPPINGS:
            mapping = self.COMMON_MAPPINGS[field]
            if response_lower in mapping:
                return ClarificationOutput(
                    field=field,
                    value=mapping[response_lower],
                    confidence=1.0,
                    understood=True
                )

        # 2. Verificar confirmação
        if response_lower in self.CONFIRMATIONS:
            if input_data.suggested_value:
                return ClarificationOutput(
                    field=field,
                    value=input_data.suggested_value,
                    confidence=1.0,
                    understood=True
                )
            else:
                return ClarificationOutput(
                    field=field,
                    value="__CONFIRM__",
                    confidence=1.0,
                    understood=True
                )

        # 3. Verificar negação
        if response_lower in self.NEGATIONS:
            return ClarificationOutput(
                field=field,
                value=None,
                confidence=0.5,
                understood=True,
                needs_followup=True,
                followup_question=f"Qual é o valor correto para {field}?"
            )

        # 4. Parsing específico por campo
        if field == "base_url":
            return self._parse_url_response(input_data)

        if field == "categories":
            return self._parse_categories_response(input_data)

        if field == "display_name" or field == "description":
            return ClarificationOutput(
                field=field,
                value=response,
                confidence=0.95,
                understood=True
            )

        # 5. Fallback: aceitar como valor direto
        return ClarificationOutput(
            field=field,
            value=response,
            confidence=0.7,
            understood=True
        )

    def _parse_url_response(self, input_data: ClarificationInput) -> ClarificationOutput:
        """Parse específico para URLs."""
        response = input_data.user_response

        # Extrair URL do texto
        url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'
        match = re.search(url_pattern, response)

        if match:
            url = match.group(0).rstrip('.,;:')
            return ClarificationOutput(
                field="base_url",
                value=url,
                confidence=0.95,
                understood=True
            )

        # Verificar se é confirmação de valor sugerido
        response_lower = response.lower()
        if response_lower in self.CONFIRMATIONS and input_data.suggested_value:
            return ClarificationOutput(
                field="base_url",
                value=input_data.suggested_value,
                confidence=1.0,
                understood=True
            )

        # Tentar adicionar https:// se parece ser domínio
        domain_pattern = r'^[a-zA-Z0-9][-a-zA-Z0-9]*(\.[a-zA-Z0-9][-a-zA-Z0-9]*)+(/.*)?$'
        if re.match(domain_pattern, response):
            return ClarificationOutput(
                field="base_url",
                value=f"https://{response}",
                confidence=0.8,
                understood=True
            )

        # Não conseguiu identificar
        return ClarificationOutput(
            field="base_url",
            value=response,
            confidence=0.5,
            understood=False,
            needs_followup=True,
            followup_question="Não consegui identificar a URL. Por favor, informe no formato: https://api.exemplo.com/v1"
        )

    def _parse_categories_response(self, input_data: ClarificationInput) -> ClarificationOutput:
        """Parse específico para categorias."""
        response = input_data.user_response.lower()

        # Categorias conhecidas
        known_categories = {
            "finance", "financeiro", "fintech",
            "erp", "gestão", "gestao",
            "crm", "vendas", "sales",
            "marketing", "mkt",
            "analytics", "análise", "analise", "bi",
            "ecommerce", "e-commerce", "loja",
            "hr", "rh", "recursos humanos",
            "logistics", "logística", "logistica",
            "communication", "comunicação", "comunicacao",
            "productivity", "produtividade",
            "storage", "armazenamento", "arquivos",
            "social", "rede social",
            "payment", "pagamento", "pix",
        }

        # Mapear para categorias padrão
        category_mapping = {
            "financeiro": "finance", "fintech": "finance",
            "gestão": "erp", "gestao": "erp",
            "vendas": "crm", "sales": "crm",
            "mkt": "marketing",
            "análise": "analytics", "analise": "analytics", "bi": "analytics",
            "e-commerce": "ecommerce", "loja": "ecommerce",
            "rh": "hr", "recursos humanos": "hr",
            "logística": "logistics", "logistica": "logistics",
            "comunicação": "communication", "comunicacao": "communication",
            "produtividade": "productivity",
            "armazenamento": "storage", "arquivos": "storage",
            "rede social": "social",
            "pagamento": "payment", "pix": "payment",
        }

        # Dividir por vírgula ou espaço
        parts = re.split(r'[,;\s]+', response)
        categories = []

        for part in parts:
            part = part.strip()
            if not part:
                continue

            # Mapear se conhecido
            if part in category_mapping:
                categories.append(category_mapping[part])
            elif part in known_categories:
                categories.append(part)
            else:
                # Aceitar categoria customizada
                categories.append(part)

        # Remover duplicatas mantendo ordem
        categories = list(dict.fromkeys(categories))

        return ClarificationOutput(
            field="categories",
            value=categories,
            confidence=0.9 if categories else 0.5,
            understood=bool(categories)
        )

    def _parse_string(self, text: str) -> ClarificationInput:
        """Parse de string não suportado diretamente."""
        raise ValueError(
            "ClarificationInput requer campos estruturados"
        )
