"""
LLM Client Module

Cliente LLM usando LiteLLM para abstração de múltiplos provedores.
Focado em tarefas específicas: extração e humanização.
"""

import json
import logging
import re
from typing import Any, Dict, Optional, TYPE_CHECKING
from pydantic import BaseModel

from litellm import acompletion
from app.configs.settings import llm_settings

if TYPE_CHECKING:
    from app.utils.prompt_loader import PromptLoader

logger = logging.getLogger(__name__)


class ExtractionResult(BaseModel):
    """Resultado de uma extração."""

    value: Any
    confidence: float
    evidence: Optional[str] = None


class LLMClient:
    """
    Cliente LLM para o pipeline de integração.

    Usa LiteLLM para suportar múltiplos provedores (OpenAI, Gemini, Claude, etc).
    Focado em tarefas específicas, não em orquestração.
    """

    def __init__(
        self,
        model: Optional[str] = None,
        prompt_loader: Optional["PromptLoader"] = None
    ):
        """
        Inicializa o cliente LLM.

        Args:
            model: Modelo a usar. Se None, usa o configurado em settings.
            prompt_loader: Loader de prompts para carregar templates.
        """
        self.model = model or self._get_default_model()
        self.temperature = 0.3  # Baixa para extração precisa
        self.max_tokens = 4096
        self.prompt_loader = prompt_loader

        # Cache de templates carregados
        self._question_templates: Optional[Dict[str, str]] = None

        logger.info(f"LLMClient inicializado com modelo: {self.model}")

    def _get_default_model(self) -> str:
        """Obtém o modelo padrão das configurações."""
        provider = str(llm_settings.llm_provider).lower()

        if provider == "litellm":
            return llm_settings.litellm_primary_model or "gemini/gemini-1.5-pro"
        elif provider == "openai":
            return f"openai/{llm_settings.openai_model}"
        else:
            return "gemini/gemini-1.5-pro"

    async def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        response_format: Optional[Dict] = None
    ) -> str:
        """
        Executa uma completion simples.

        Args:
            prompt: Prompt do usuário
            system_prompt: Prompt de sistema opcional
            temperature: Temperatura (0-1)
            response_format: Formato de resposta (ex: {"type": "json_object"})

        Returns:
            Texto da resposta
        """
        messages = []

        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        messages.append({"role": "user", "content": prompt})

        try:
            kwargs = {
                "model": self.model,
                "messages": messages,
                "temperature": temperature or self.temperature,
                "max_tokens": self.max_tokens,
            }

            if response_format:
                kwargs["response_format"] = response_format

            response = await acompletion(**kwargs)

            content = response.choices[0].message.content
            logger.debug(f"LLM response received: {len(content)} chars")

            return content

        except Exception as e:
            logger.error(f"Erro na chamada LLM: {str(e)}")
            raise

    async def extract_json(
        self,
        content: str,
        extraction_prompt: str,
        schema_hint: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Extrai dados estruturados de conteúdo.

        Args:
            content: Conteúdo a analisar (documentação, texto, etc)
            extraction_prompt: Prompt de extração
            schema_hint: Dica do schema esperado

        Returns:
            Dicionário com dados extraídos
        """
        full_prompt = f"""
{extraction_prompt}

{f"Schema esperado: {schema_hint}" if schema_hint else ""}

Conteúdo a analisar:
---
{content[:50000]}  # Limitar para evitar tokens excessivos
---

IMPORTANTE: Responda APENAS com JSON válido, sem texto adicional.
"""

        try:
            response = await self.complete(
                prompt=full_prompt,
                temperature=0.1,  # Bem baixa para extração
            )

            # Tentar parsear JSON
            json_str = self._extract_json_from_text(response)
            return json.loads(json_str)

        except json.JSONDecodeError as e:
            logger.warning(f"Falha ao parsear JSON: {e}. Tentando correção...")

            # Tentar corrigir
            correction_prompt = f"""
O JSON abaixo está inválido. Corrija e retorne apenas o JSON válido:

{response}

Erro: {str(e)}
"""
            corrected = await self.complete(prompt=correction_prompt, temperature=0)

            try:
                json_str = self._extract_json_from_text(corrected)
                return json.loads(json_str)
            except json.JSONDecodeError:
                logger.error("Falha ao corrigir JSON")
                return {}

    async def generate_question(
        self,
        field: str,
        context: Dict[str, Any],
        extracted_value: Optional[Any] = None,
        confidence: Optional[float] = None
    ) -> str:
        """
        Gera uma pergunta humanizada para clarificação.

        Args:
            field: Nome do campo a clarificar
            context: Contexto da integração
            extracted_value: Valor extraído (se houver)
            confidence: Confiança na extração

        Returns:
            Pergunta formatada
        """
        # Templates para campos comuns (evita chamada ao LLM)
        templates = self._get_question_templates()

        if field in templates:
            template = templates[field]
            detected = ""
            if extracted_value:
                detected = f"\n\n(Valor detectado: `{extracted_value}` - está correto?)"
            return template + detected

        # Fallback: usar LLM com prompt do arquivo
        if self.prompt_loader:
            try:
                prompt = self.prompt_loader.format(
                    "generate_question",
                    field=field,
                    display_name=context.get('display_name', 'API'),
                    extracted_value=extracted_value or 'Nenhum',
                    confidence=f"{(confidence or 0):.0%}"
                )
                return await self.complete(prompt=prompt, temperature=0.5)
            except (FileNotFoundError, ValueError) as e:
                logger.warning(f"Erro ao carregar prompt generate_question: {e}")

        # Fallback inline
        prompt = f"""
Você precisa perguntar ao usuário sobre o campo "{field}" de uma API.

Contexto:
- Integração: {context.get('display_name', 'API')}
- Valor detectado: {extracted_value or 'Nenhum'}
- Confiança: {confidence or 0:.0%}

Gere UMA pergunta curta, clara e amigável.
Use markdown para formatação (negrito para destaque).
Inclua exemplos práticos se aplicável.

Responda APENAS com a pergunta, sem explicações adicionais.
"""

        return await self.complete(prompt=prompt, temperature=0.5)

    async def interpret_response(
        self,
        field: str,
        question: str,
        user_response: str
    ) -> Dict[str, Any]:
        """
        Interpreta a resposta do usuário.

        Args:
            field: Campo sendo clarificado
            question: Pergunta que foi feita
            user_response: Resposta do usuário

        Returns:
            Dict com value, understood, needs_followup
        """
        # Mapeamentos diretos para respostas comuns
        direct_mapping = self._try_direct_mapping(field, user_response)
        if direct_mapping:
            return direct_mapping

        # Usar LLM para interpretar com prompt do arquivo
        prompt = None
        if self.prompt_loader:
            try:
                prompt = self.prompt_loader.format(
                    "interpret_response",
                    field=field,
                    question=question,
                    user_response=user_response
                )
            except (FileNotFoundError, ValueError) as e:
                logger.warning(f"Erro ao carregar prompt interpret_response: {e}")

        # Fallback inline
        if not prompt:
            prompt = f"""
Interprete a resposta do usuário sobre o campo "{field}".

Pergunta feita: {question}
Resposta do usuário: {user_response}

Retorne JSON:
{{
    "value": "valor extraído da resposta",
    "understood": true/false,
    "needs_followup": true/false,
    "followup_question": "pergunta adicional se needs_followup=true"
}}
"""

        try:
            result = await self.extract_json(
                content=user_response,
                extraction_prompt=prompt
            )
            return result
        except Exception:
            return {
                "value": user_response,
                "understood": True,
                "needs_followup": False
            }

    def _extract_json_from_text(self, text: str) -> str:
        """Extrai JSON de texto que pode conter markdown ou outros elementos."""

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

    def _get_question_templates(self) -> Dict[str, str]:
        """Retorna templates de perguntas para campos comuns."""
        # Usar cache se já carregado
        if self._question_templates is not None:
            return self._question_templates

        # Se temos prompt_loader, carregar do arquivo
        if self.prompt_loader:
            try:
                content = self.prompt_loader.load("question_templates")
                self._question_templates = self._parse_question_templates(content)
                return self._question_templates
            except FileNotFoundError:
                logger.warning("question_templates.md não encontrado, usando fallback")

        # Fallback inline
        self._question_templates = {
            "display_name": "Qual é o **nome** dessa integração?\n\n_Exemplo: ContaAzul, Omie, Pipedrive_",
            "description": "Me dê uma **breve descrição** do que essa integração faz.\n\n_Exemplo: Sistema de gestão financeira para pequenas empresas_",
            "base_url": "Qual é a **URL base** da API?\n\n_Exemplo: https://api.contaazul.com/v1_",
            "auth_mode": "Qual tipo de **autenticação** essa API usa?\n\n1. **API Key** - Chave de API no header ou query\n2. **OAuth2** - Fluxo de autorização com tokens\n3. **Bearer Token** - Token JWT no header Authorization\n4. **Basic Auth** - Usuário e senha em Base64\n5. **Nenhuma** - API pública sem autenticação\n\n_Digite o número ou o nome_",
            "auth_params": "Para a autenticação configurada, preciso saber:\n\n- **Nome do parâmetro** (ex: X-API-Key, Authorization)\n- **Onde enviar** (header, query, body)\n\n_Exemplo: X-API-Key no header_",
            "categories": "Em quais **categorias** essa API se encaixa?\n\n_Exemplos: finance, erp, crm, marketing, analytics, ecommerce_\n\n_Separe por vírgula se for mais de uma_",
        }
        return self._question_templates

    def _parse_question_templates(self, content: str) -> Dict[str, str]:
        """Parseia o arquivo de templates de perguntas."""
        templates = {}
        current_field = None
        current_content = []

        for line in content.split("\n"):
            # Detectar novo campo (## field_name)
            if line.startswith("## "):
                # Salvar campo anterior
                if current_field and current_content:
                    templates[current_field] = "\n".join(current_content).strip()

                current_field = line[3:].strip()
                current_content = []
            elif current_field:
                current_content.append(line)

        # Salvar último campo
        if current_field and current_content:
            templates[current_field] = "\n".join(current_content).strip()

        return templates

    def _try_direct_mapping(
        self,
        field: str,
        response: str
    ) -> Optional[Dict[str, Any]]:
        """Tenta mapear resposta diretamente sem usar LLM."""
        response_lower = response.strip().lower()

        mappings = {
            "auth_mode": {
                "1": "API_KEY", "api key": "API_KEY", "apikey": "API_KEY",
                "api-key": "API_KEY", "chave": "API_KEY",
                "2": "OAUTH2", "oauth": "OAUTH2", "oauth2": "OAUTH2",
                "3": "BEARER", "bearer": "BEARER", "token": "BEARER", "jwt": "BEARER",
                "4": "BASIC_AUTH", "basic": "BASIC_AUTH", "basic auth": "BASIC_AUTH",
                "5": "NONE", "nenhuma": "NONE", "nenhum": "NONE",
                "não": "NONE", "nao": "NONE", "none": "NONE",
            },
            "auth_in": {
                "1": "header", "header": "header", "cabeçalho": "header",
                "2": "query", "query": "query", "url": "query",
                "3": "body", "body": "body", "corpo": "body",
            }
        }

        if field in mappings:
            mapping = mappings[field]
            if response_lower in mapping:
                return {
                    "value": mapping[response_lower],
                    "understood": True,
                    "needs_followup": False
                }

        # Confirmações genéricas
        if response_lower in ["sim", "yes", "s", "y", "correto", "isso", "ok"]:
            return {
                "value": "__CONFIRM__",  # Sinal para manter valor anterior
                "understood": True,
                "needs_followup": False
            }

        return None
