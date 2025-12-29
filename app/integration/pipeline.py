"""
Integration Pipeline Controller

Controlador principal do pipeline de criação de integrações.
Python controla o fluxo, LLM processa conteúdo.
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from app.integration.state import (
    IntegrationState,
    PipelineStep,
    PipelineResponse,
    FieldConfidence,
    EndpointConfig,
)
from app.integration.llm_client import LLMClient
from app.integration.parsers import (
    IdentificationInputParser,
    IdentificationOutput,
    ExtractionOutputParser,
    ClarificationInputParser,
    EndpointOutputParser,
)
from app.utils.prompt_loader import PromptLoader

# Web scraping imports (lazy loaded para não bloquear se Playwright não estiver instalado)
try:
    from app.services.web_scraper.playwright_engine import PlaywrightEngine
    from app.services.web_scraper.content_extractor import ContentExtractor, ExtractedDocumentation
    from app.services.web_scraper.documentation_crawler import DocumentationCrawler
    WEB_SCRAPER_AVAILABLE = True
except ImportError:
    WEB_SCRAPER_AVAILABLE = False
    PlaywrightEngine = None
    ContentExtractor = None
    DocumentationCrawler = None

logger = logging.getLogger(__name__)


# Diretório de prompts do módulo integration
PROMPTS_DIR = Path(__file__).parent / "prompts"


class IntegrationPipeline:
    """
    Pipeline determinístico para criação de integrações.

    PRINCÍPIO: Python controla o fluxo, LLM processa conteúdo.

    O pipeline segue etapas fixas, usando LLM apenas para:
    - Extração de informações de documentação
    - Geração de perguntas humanizadas
    - Interpretação de respostas do usuário

    Atributos:
        state: Estado centralizado da integração
        llm: Cliente LLM (LiteLLM)
        confidence_threshold: Limiar de confiança para clarificação
    """

    CONFIDENCE_THRESHOLD = 0.7

    def __init__(
        self,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
        organization_id: Optional[str] = None
    ):
        """
        Inicializa o pipeline.

        Args:
            session_id: ID da sessão (gerado automaticamente se não fornecido)
            user_id: ID do usuário
            organization_id: ID da organização
        """
        self.state = IntegrationState(
            user_id=user_id,
            organization_id=organization_id
        )

        if session_id:
            self.state.session_id = session_id

        # Prompt Loader para carregar prompts do diretório
        self.prompt_loader = PromptLoader(PROMPTS_DIR)

        # LLM Client com acesso ao prompt loader
        self.llm = LLMClient(prompt_loader=self.prompt_loader)

        # Parsers com acesso ao prompt loader
        self.identification_parser = IdentificationInputParser()
        self.extraction_parser = ExtractionOutputParser(prompt_loader=self.prompt_loader)
        self.clarification_parser = ClarificationInputParser()
        self.endpoint_parser = EndpointOutputParser(prompt_loader=self.prompt_loader)

        logger.info(f"Pipeline iniciado - Session: {self.state.session_id}")

    async def process_input(self, user_input: Dict[str, Any]) -> PipelineResponse:
        """
        Processa input do usuário e retorna próxima ação.

        Este é o ponto de entrada principal do pipeline.
        Delega para handlers específicos baseado na etapa atual.

        Args:
            user_input: Dados do usuário (varia por etapa)

        Returns:
            PipelineResponse com próxima ação
        """
        self.state.update_timestamp()
        step = PipelineStep(self.state.current_step)

        logger.info(f"Processando input - Step: {step}, Input keys: {list(user_input.keys())}")

        try:
            if step == PipelineStep.IDENTIFICATION:
                return await self._handle_identification(user_input)

            elif step == PipelineStep.IMPORT:
                return await self._handle_import(user_input)

            elif step == PipelineStep.EXTRACTION:
                return await self._handle_extraction()

            elif step == PipelineStep.CLARIFICATION:
                return await self._handle_clarification(user_input)

            elif step == PipelineStep.ENDPOINTS_DISCOVERY:
                return await self._handle_endpoints_discovery()

            elif step == PipelineStep.ENDPOINT_DETAILS:
                return await self._handle_endpoint_details(user_input)

            elif step == PipelineStep.REVIEW:
                return await self._handle_review(user_input)

            elif step == PipelineStep.EXPORT:
                return await self._handle_export(user_input)

            elif step == PipelineStep.VALIDATION:
                return await self._handle_validation()

            elif step == PipelineStep.COMPLETED:
                return self._build_response(
                    next_action="done",
                    message="Pipeline concluído!"
                )

            else:
                return self._build_response(
                    success=False,
                    errors=[f"Etapa desconhecida: {step}"]
                )

        except Exception as e:
            logger.exception(f"Erro no pipeline: {str(e)}")
            return self._build_response(
                success=False,
                next_action="error",
                errors=[str(e)]
            )

    async def _handle_identification(self, user_input: Dict[str, Any]) -> PipelineResponse:
        """
        Etapa 1: Identificação da integração.

        Coleta: display_name, description, logo_url
        Gera: slug
        """
        # Validar input
        result = self.identification_parser.parse(user_input)

        if not result.success:
            return self._build_response(
                success=False,
                errors=result.errors,
                message="Dados de identificação inválidos"
            )

        # Gerar output com slug
        output = IdentificationOutput.from_input(result.data)

        # Atualizar estado
        self.state.display_name = FieldConfidence(
            value=output.display_name,
            confidence=1.0,
            source="user_input"
        )
        self.state.description = FieldConfidence(
            value=output.description,
            confidence=1.0,
            source="user_input"
        )
        self.state.slug = output.slug
        self.state.logo_url = output.logo_url

        # Atualizar YAML draft
        self._update_yaml_draft()

        # Avançar para importação
        self.state.current_step = PipelineStep.IMPORT

        logger.info(f"Identificação concluída - Slug: {output.slug}")

        return self._build_response(
            next_action="continue",
            message=f"Integração '{output.display_name}' identificada. Agora envie a documentação."
        )

    async def _handle_import(self, user_input: Dict[str, Any]) -> PipelineResponse:
        """
        Etapa 2: Importação da documentação.

        Aceita: arquivo (PDF, DOCX, MD, YAML, JSON) ou URL

        Fluxo:
        1. Se URL → tenta fetch simples (pode ser Swagger JSON)
        2. Se URL retorna HTML → usa Playwright para renderizar e extrair
        3. Se arquivo → processa conteúdo diretamente
        """
        source_type = user_input.get("source_type")  # "file" ou "url"
        content = user_input.get("content")
        url = user_input.get("url")
        file_format = user_input.get("format")  # "swagger", "openapi", "html", "pdf"

        if not content and not url:
            return self._build_response(
                success=False,
                errors=["Envie um arquivo ou URL de documentação"]
            )

        # Salvar no estado
        self.state.source_type = source_type
        self.state.source_url = url

        # Se temos URL mas não content, precisamos buscar
        if url and not content:
            return await self._handle_import_url(url)

        # Se temos content, processar diretamente
        self.state.source_content = content
        self.state.source_format = file_format

        # Se for Swagger/OpenAPI JSON, fazer extração determinística
        if file_format in ["swagger", "openapi"] and content:
            try:
                swagger_data = json.loads(content) if isinstance(content, str) else content
                return await self._handle_swagger_extraction(swagger_data)
            except json.JSONDecodeError:
                pass  # Não é JSON válido, usar LLM

        # Avançar para extração com LLM
        self.state.current_step = PipelineStep.EXTRACTION

        logger.info(f"Documentação importada - Tipo: {source_type}, Formato: {file_format}")

        return await self._handle_extraction()

    async def _handle_import_url(self, url: str) -> PipelineResponse:
        """
        Busca e processa documentação de uma URL.

        Estratégia:
        1. Tenta fetch HTTP simples primeiro
        2. Se for JSON (Swagger/OpenAPI), usa extração determinística
        3. Se for HTML, usa Playwright + ContentExtractor
        """
        logger.info(f"Buscando documentação de URL: {url}")

        # 1. Tentar fetch HTTP simples primeiro
        try:
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                response = await client.get(url, headers={
                    "User-Agent": "Mozilla/5.0 (compatible; VerssionBot/1.0)"
                })
                response.raise_for_status()

                content_type = response.headers.get('content-type', '').lower()

                # 2. Se for JSON, pode ser Swagger/OpenAPI
                if 'application/json' in content_type or url.endswith('.json'):
                    try:
                        swagger_data = response.json()
                        # Verificar se é Swagger/OpenAPI
                        if 'swagger' in swagger_data or 'openapi' in swagger_data:
                            logger.info("URL retornou Swagger/OpenAPI JSON")
                            self.state.source_content = response.text
                            self.state.source_format = "swagger" if "swagger" in swagger_data else "openapi"
                            return await self._handle_swagger_extraction(swagger_data)
                    except json.JSONDecodeError:
                        pass  # Não é JSON válido

                # 3. Se for HTML, usar web scraping
                if 'text/html' in content_type:
                    return await self._handle_import_html_url(url)

                # 4. Outros formatos - salvar como conteúdo e processar
                self.state.source_content = response.text
                self.state.source_format = "text"
                self.state.current_step = PipelineStep.EXTRACTION
                return await self._handle_extraction()

        except httpx.HTTPError as e:
            logger.warning(f"Fetch HTTP simples falhou: {e}. Tentando Playwright...")
            # Se fetch simples falhar, tentar com Playwright (pode ser página com JS)
            return await self._handle_import_html_url(url)
        except Exception as e:
            logger.error(f"Erro ao buscar URL: {e}")
            return self._build_response(
                success=False,
                errors=[f"Erro ao buscar URL: {str(e)}"]
            )

    async def _handle_import_html_url(self, url: str) -> PipelineResponse:
        """
        Processa URL de documentação HTML usando Playwright.

        Usa DocumentationCrawler para:
        - Renderizar páginas com JavaScript
        - Navegar entre páginas de documentação
        - Extrair endpoints, base_url, auth
        """
        if not WEB_SCRAPER_AVAILABLE:
            return self._build_response(
                success=False,
                errors=[
                    "Web scraping não disponível. Instale Playwright: pip install playwright && playwright install chromium"
                ]
            )

        logger.info(f"Usando Playwright para renderizar: {url}")

        try:
            # Inicializar componentes de web scraping
            engine = PlaywrightEngine()
            extractor = ContentExtractor()
            crawler = DocumentationCrawler(
                engine=engine,
                extractor=extractor,
                max_pages=10,  # Limitar para não demorar muito
                same_domain_only=True
            )

            # Crawl da documentação
            docs = await crawler.crawl(url, depth=2)

            if not docs:
                return self._build_response(
                    success=False,
                    errors=["Não foi possível extrair conteúdo da URL"]
                )

            # Mesclar todas as páginas
            merged_doc = crawler.merge_documentation(docs)

            # Converter para estado do pipeline
            return await self._process_extracted_documentation(merged_doc)

        except Exception as e:
            logger.exception(f"Erro no web scraping: {e}")
            return self._build_response(
                success=False,
                errors=[f"Erro ao processar documentação: {str(e)}"]
            )

    async def _process_extracted_documentation(
        self,
        doc: "ExtractedDocumentation"
    ) -> PipelineResponse:
        """
        Converte ExtractedDocumentation para o estado do pipeline.

        Args:
            doc: Documentação extraída pelo web scraper

        Returns:
            PipelineResponse com próxima ação
        """
        logger.info(f"Processando documentação extraída: {len(doc.endpoints)} endpoints")

        # Salvar conteúdo raw para LLM refinar se necessário
        self.state.source_content = doc.raw_markdown
        self.state.source_format = "html"

        # Base URL
        if doc.base_url:
            self.state.base_url = FieldConfidence(
                value=doc.base_url,
                confidence=0.8,  # Extraído automaticamente
                source="web_scraper"
            )

        # Autenticação
        if doc.authentication_info:
            auth_mode = self._detect_auth_mode(doc.authentication_info)
            if auth_mode:
                self.state.auth_mode = FieldConfidence(
                    value=auth_mode,
                    confidence=0.7,
                    source="web_scraper"
                )

        # Endpoints
        for ep in doc.endpoints:
            self.state.endpoints.append(EndpointConfig(
                path=ep.path,
                method=ep.method,
                summary=ep.summary,
                description=ep.description,
                confidence=0.7  # Extraído automaticamente, pode precisar refinamento
            ))

        # Atualizar YAML draft
        self._update_yaml_draft()

        # Verificar se precisa clarificação
        fields_needing_clarification = []

        if not self.state.base_url:
            fields_needing_clarification.append("base_url")
        elif self.state.base_url.confidence < self.CONFIDENCE_THRESHOLD:
            fields_needing_clarification.append("base_url")

        if not self.state.auth_mode:
            fields_needing_clarification.append("auth_mode")
        elif self.state.auth_mode.confidence < self.CONFIDENCE_THRESHOLD:
            fields_needing_clarification.append("auth_mode")

        if fields_needing_clarification:
            self.state.fields_needing_clarification = fields_needing_clarification
            self.state.current_step = PipelineStep.CLARIFICATION

            first_field = fields_needing_clarification[0]
            self.state.current_clarification_field = first_field

            question = await self.llm.generate_question(
                field=first_field,
                context={"display_name": self.state.display_name.value if self.state.display_name else "API"},
                extracted_value=getattr(self.state, first_field, None)
            )

            return self._build_response(
                next_action="ask_user",
                question=question,
                question_field=first_field,
                fields_pending=fields_needing_clarification,
                extraction_preview={
                    "base_url": self.state.base_url.value if self.state.base_url else None,
                    "auth_mode": self.state.auth_mode.value if self.state.auth_mode else None,
                    "endpoints_found": len(self.state.endpoints)
                }
            )

        # Tudo ok, ir para review
        self.state.current_step = PipelineStep.REVIEW

        return self._build_response(
            next_action="continue",
            message=f"Documentação processada! {len(self.state.endpoints)} endpoints extraídos.",
            extraction_preview={
                "base_url": self.state.base_url.value if self.state.base_url else None,
                "auth_mode": self.state.auth_mode.value if self.state.auth_mode else None,
                "endpoints": len(self.state.endpoints)
            }
        )

    def _detect_auth_mode(self, auth_info: str) -> Optional[str]:
        """Detecta o modo de autenticação a partir da descrição."""
        auth_lower = auth_info.lower()

        if 'oauth2' in auth_lower or 'oauth 2' in auth_lower:
            return "OAUTH2"
        elif 'bearer' in auth_lower or 'jwt' in auth_lower:
            return "BEARER"
        elif 'api key' in auth_lower or 'apikey' in auth_lower or 'x-api-key' in auth_lower:
            return "API_KEY"
        elif 'basic' in auth_lower:
            return "BASIC_AUTH"

        return None

    async def _handle_swagger_extraction(self, swagger: Dict[str, Any]) -> PipelineResponse:
        """
        Extração determinística de Swagger/OpenAPI.

        Não usa LLM - parsing direto do JSON.
        """
        logger.info("Extração determinística de Swagger iniciada")

        # Usar parser de extração
        extraction = self.extraction_parser.parse_swagger(swagger)

        # Atualizar estado com campos extraídos
        if extraction.base_url:
            self.state.base_url = extraction.base_url
        if extraction.auth_mode:
            self.state.auth_mode = extraction.auth_mode
        if extraction.auth_params:
            self.state.auth_params = extraction.auth_params
        if extraction.auth_in:
            self.state.auth_in = extraction.auth_in

        # Usar parser de endpoints
        endpoints_result = self.endpoint_parser.parse_from_swagger(swagger)

        # Converter para EndpointConfig
        for ep in endpoints_result.endpoints:
            self.state.endpoints.append(EndpointConfig(
                path=ep.path,
                method=ep.method,
                summary=ep.summary,
                description=ep.description,
                pagination=ep.pagination.model_dump() if ep.pagination else None,
                incremental=ep.incremental.model_dump() if ep.incremental else None,
                response_key=ep.response_key,
                response_type=ep.response_type,
                pk=ep.pk,
                schema_properties=ep.schema_properties,
                tags=ep.tags,
                confidence=ep.confidence
            ))

        # Atualizar YAML
        self._update_yaml_draft()

        # Verificar campos que precisam de clarificação
        low_confidence = extraction.get_low_confidence_fields(self.CONFIDENCE_THRESHOLD)

        if low_confidence:
            self.state.fields_needing_clarification = low_confidence
            self.state.current_step = PipelineStep.CLARIFICATION

            # Gerar primeira pergunta
            first_field = low_confidence[0]
            question = await self.llm.generate_question(
                field=first_field,
                context={"display_name": self.state.display_name.value if self.state.display_name else "API"},
                extracted_value=getattr(self.state, first_field, None)
            )

            return self._build_response(
                next_action="ask_user",
                question=question,
                question_field=first_field,
                fields_pending=low_confidence,
                extraction_preview={
                    "base_url": extraction.base_url.value if extraction.base_url else None,
                    "auth_mode": extraction.auth_mode.value if extraction.auth_mode else None,
                    "endpoints_found": extraction.endpoints_found
                }
            )

        # Tudo extraído com confiança! Ir para review
        self.state.current_step = PipelineStep.REVIEW

        logger.info(f"Swagger extraído - {len(self.state.endpoints)} endpoints")

        return self._build_response(
            next_action="continue",
            message=f"Extração concluída! {len(self.state.endpoints)} endpoints encontrados.",
            extraction_preview={
                "base_url": self.state.base_url.value if self.state.base_url else None,
                "auth_mode": self.state.auth_mode.value if self.state.auth_mode else None,
                "endpoints": len(self.state.endpoints)
            }
        )

    async def _handle_extraction(self) -> PipelineResponse:
        """
        Etapa 3: Extração automática usando LLM.

        Usa LLM para extrair informações de documentação não estruturada.
        """
        if not self.state.source_content:
            return self._build_response(
                success=False,
                errors=["Nenhum conteúdo para extrair"]
            )

        logger.info("Iniciando extração com LLM")

        # Preparar prompt
        format_instructions = self.extraction_parser.get_format_instructions()

        extraction_prompt = f"""
{format_instructions}

Analise a documentação abaixo e extraia as informações:

{self.state.source_content[:30000]}
"""

        try:
            # Chamar LLM
            result = await self.llm.extract_json(
                content=self.state.source_content[:30000],
                extraction_prompt=format_instructions
            )

            # Parsear resultado
            parse_result = self.extraction_parser.parse(json.dumps(result))

            if not parse_result.success:
                logger.warning(f"Falha ao parsear extração: {parse_result.errors}")
                # Continuar com clarificação manual
                self.state.fields_needing_clarification = ["base_url", "auth_mode"]
                self.state.current_step = PipelineStep.CLARIFICATION

                question = await self.llm.generate_question(
                    field="base_url",
                    context={"display_name": self.state.display_name.value if self.state.display_name else "API"}
                )

                return self._build_response(
                    next_action="ask_user",
                    question=question,
                    question_field="base_url",
                    fields_pending=["base_url", "auth_mode"]
                )

            extraction = parse_result.data

            # Atualizar estado
            if extraction.base_url:
                self.state.base_url = extraction.base_url
            if extraction.auth_mode:
                self.state.auth_mode = extraction.auth_mode
            if extraction.auth_params:
                self.state.auth_params = extraction.auth_params
            if extraction.auth_in:
                self.state.auth_in = extraction.auth_in

            # Verificar campos de baixa confiança
            low_confidence = extraction.get_low_confidence_fields(self.CONFIDENCE_THRESHOLD)

            if low_confidence:
                self.state.fields_needing_clarification = low_confidence
                self.state.current_step = PipelineStep.CLARIFICATION

                first_field = low_confidence[0]
                self.state.current_clarification_field = first_field

                extracted_value = getattr(extraction, first_field)

                question = await self.llm.generate_question(
                    field=first_field,
                    context={"display_name": self.state.display_name.value if self.state.display_name else "API"},
                    extracted_value=extracted_value.value if extracted_value else None,
                    confidence=extracted_value.confidence if extracted_value else 0
                )

                return self._build_response(
                    next_action="ask_user",
                    question=question,
                    question_field=first_field,
                    fields_pending=low_confidence
                )

            # Avançar para descoberta de endpoints
            self.state.current_step = PipelineStep.ENDPOINTS_DISCOVERY
            return await self._handle_endpoints_discovery()

        except Exception as e:
            logger.exception(f"Erro na extração: {str(e)}")
            return self._build_response(
                success=False,
                errors=[f"Erro na extração: {str(e)}"]
            )

    async def _handle_clarification(self, user_input: Dict[str, Any]) -> PipelineResponse:
        """
        Etapa 4: Clarificação de campos ambíguos.

        Processa resposta do usuário e avança ou pede mais informações.
        """
        from app.integration.parsers import ClarificationInput

        user_response = user_input.get("message", user_input.get("response", ""))
        current_field = self.state.current_clarification_field or user_input.get("field")

        if not current_field or not user_response:
            return self._build_response(
                success=False,
                errors=["Campo ou resposta não informados"]
            )

        logger.info(f"Processando clarificação - Field: {current_field}, Response: {user_response[:50]}")

        # Parsear resposta
        clarification_input = ClarificationInput(
            field=current_field,
            user_response=user_response,
            original_question="",  # Não temos aqui
            suggested_value=getattr(self.state, current_field, None)
        )

        result = self.clarification_parser.parse_response(clarification_input)

        if not result.understood or result.needs_followup:
            # Precisa de mais informação
            return self._build_response(
                next_action="ask_user",
                question=result.followup_question or f"Pode esclarecer o valor para {current_field}?",
                question_field=current_field
            )

        # Atualizar campo no estado
        if result.value != "__CONFIRM__":
            setattr(self.state, current_field, FieldConfidence(
                value=result.value,
                confidence=result.confidence,
                source="user_input"
            ))

        # Remover campo da lista de pendentes
        if current_field in self.state.fields_needing_clarification:
            self.state.fields_needing_clarification.remove(current_field)

        # Salvar histórico
        self.state.clarification_history.append({
            "field": current_field,
            "response": user_response,
            "value": result.value
        })

        # Verificar se há mais campos pendentes
        if self.state.fields_needing_clarification:
            next_field = self.state.fields_needing_clarification[0]
            self.state.current_clarification_field = next_field

            question = await self.llm.generate_question(
                field=next_field,
                context={"display_name": self.state.display_name.value if self.state.display_name else "API"},
                extracted_value=getattr(self.state, next_field, None)
            )

            return self._build_response(
                next_action="ask_user",
                question=question,
                question_field=next_field,
                fields_pending=self.state.fields_needing_clarification
            )

        # Todos os campos clarificados! Avançar
        self._update_yaml_draft()

        if not self.state.endpoints:
            self.state.current_step = PipelineStep.ENDPOINTS_DISCOVERY
            return await self._handle_endpoints_discovery()
        else:
            self.state.current_step = PipelineStep.REVIEW
            return self._build_response(
                next_action="continue",
                message="Configuração básica concluída! Revise o YAML gerado."
            )

    async def _handle_endpoints_discovery(self) -> PipelineResponse:
        """
        Etapa 5: Descoberta de endpoints.

        Se já temos endpoints (de Swagger), pula.
        Se não, tenta extrair ou pede ao usuário.
        """
        if self.state.endpoints:
            # Já temos endpoints
            self.state.current_step = PipelineStep.REVIEW
            return self._build_response(
                next_action="continue",
                message=f"{len(self.state.endpoints)} endpoints configurados."
            )

        # Tentar extrair endpoints do conteúdo
        if self.state.source_content:
            format_instructions = self.endpoint_parser.get_format_instructions()

            try:
                result = await self.llm.extract_json(
                    content=self.state.source_content[:30000],
                    extraction_prompt=format_instructions
                )

                parse_result = self.endpoint_parser.parse(json.dumps(result))

                if parse_result.success and parse_result.data.endpoints:
                    for ep in parse_result.data.endpoints:
                        self.state.endpoints.append(EndpointConfig(
                            path=ep.path,
                            method=ep.method,
                            summary=ep.summary,
                            description=ep.description,
                            pagination=ep.pagination.model_dump() if ep.pagination else None,
                            incremental=ep.incremental.model_dump() if ep.incremental else None,
                            response_key=ep.response_key,
                            response_type=ep.response_type,
                            pk=ep.pk,
                            schema_properties=ep.schema_properties,
                            tags=ep.tags,
                            confidence=ep.confidence
                        ))

                    self._update_yaml_draft()
                    self.state.current_step = PipelineStep.REVIEW

                    return self._build_response(
                        next_action="continue",
                        message=f"{len(self.state.endpoints)} endpoints extraídos da documentação."
                    )

            except Exception as e:
                logger.warning(f"Falha ao extrair endpoints: {str(e)}")

        # Não conseguiu extrair - pedir ao usuário
        return self._build_response(
            next_action="ask_user",
            question="""Não encontrei endpoints automaticamente.

Você pode:
1. **Enviar outro arquivo** com a documentação dos endpoints
2. **Informar manualmente** no formato: `GET /path - descrição`

Como prefere proceder?""",
            question_field="endpoints_input"
        )

    async def _handle_endpoint_details(self, user_input: Dict[str, Any]) -> PipelineResponse:
        """
        Etapa 6: Detalhes por endpoint (se necessário).

        Permite refinar configuração de endpoints individuais.
        """
        # Por enquanto, apenas avança para review
        self.state.current_step = PipelineStep.REVIEW
        return self._build_response(
            next_action="continue",
            message="Endpoints configurados."
        )

    async def _handle_review(self, user_input: Dict[str, Any]) -> PipelineResponse:
        """
        Etapa 7: Revisão e edição.

        Usuário pode editar YAML diretamente.
        """
        action = user_input.get("action", "view")

        if action == "edit":
            yaml_content = user_input.get("yaml_content")
            if yaml_content:
                # Atualizar YAML draft
                import yaml as yaml_lib
                try:
                    self.state.yaml_draft = yaml_lib.safe_load(yaml_content)
                    return self._build_response(
                        next_action="continue",
                        message="YAML atualizado com sucesso."
                    )
                except yaml_lib.YAMLError as e:
                    return self._build_response(
                        success=False,
                        errors=[f"YAML inválido: {str(e)}"]
                    )

        elif action == "confirm":
            self.state.current_step = PipelineStep.VALIDATION
            return await self._handle_validation()

        # Default: mostrar YAML atual
        return self._build_response(
            next_action="continue",
            message="Revise o YAML e confirme quando estiver pronto."
        )

    async def _handle_export(self, user_input: Dict[str, Any]) -> PipelineResponse:
        """
        Etapa 8: Exportação.

        Gera YAML final e salva no Qdrant.
        """
        import yaml as yaml_lib

        self._update_yaml_draft()

        yaml_content = yaml_lib.dump(
            self.state.yaml_draft,
            default_flow_style=False,
            allow_unicode=True,
            sort_keys=False
        )

        self.state.current_step = PipelineStep.COMPLETED

        return self._build_response(
            next_action="done",
            message="Integração exportada com sucesso!",
            extraction_preview={
                "yaml_content": yaml_content,
                "endpoints_count": len(self.state.endpoints)
            }
        )

    async def _handle_validation(self) -> PipelineResponse:
        """
        Etapa 9: Validação final.

        Verifica integridade do YAML gerado.
        """
        errors = []
        warnings = []

        # Validar campos obrigatórios
        if not self.state.display_name:
            errors.append("display_name é obrigatório")

        if not self.state.base_url:
            errors.append("base_url é obrigatória")

        if not self.state.endpoints:
            warnings.append("Nenhum endpoint configurado")

        self.state.validation_errors = errors
        self.state.validation_warnings = warnings

        if errors:
            return self._build_response(
                success=False,
                errors=errors,
                message="Validação falhou. Corrija os erros."
            )

        # Validação OK - ir para export
        self.state.current_step = PipelineStep.EXPORT
        return await self._handle_export({})

    def _update_yaml_draft(self):
        """Atualiza o YAML draft baseado no estado atual."""
        self.state.yaml_draft = self.state.to_yaml_dict()

    def _build_response(
        self,
        success: bool = True,
        next_action: str = "continue",
        question: Optional[str] = None,
        question_field: Optional[str] = None,
        fields_pending: Optional[list] = None,
        extraction_preview: Optional[Dict] = None,
        errors: Optional[list] = None,
        message: Optional[str] = None
    ) -> PipelineResponse:
        """Constrói resposta padronizada."""
        return PipelineResponse(
            success=success,
            session_id=self.state.session_id,
            step=PipelineStep(self.state.current_step),
            yaml_update=self.state.yaml_draft,
            next_action=next_action,
            question=question,
            question_field=question_field,
            fields_pending=fields_pending or [],
            extraction_preview=extraction_preview,
            errors=errors or [],
            message=message,
            progress_percentage=self.state.get_progress_percentage()
        )

    def get_state(self) -> IntegrationState:
        """Retorna o estado atual."""
        return self.state

    def get_yaml(self) -> str:
        """Retorna YAML formatado."""
        import yaml as yaml_lib

        self._update_yaml_draft()

        return yaml_lib.dump(
            self.state.yaml_draft,
            default_flow_style=False,
            allow_unicode=True,
            sort_keys=False
        )


# Cache de pipelines por sessão
_pipelines: Dict[str, IntegrationPipeline] = {}


def get_pipeline(session_id: str) -> Optional[IntegrationPipeline]:
    """Obtém pipeline por session_id."""
    return _pipelines.get(session_id)


def create_pipeline(
    user_id: Optional[str] = None,
    organization_id: Optional[str] = None
) -> IntegrationPipeline:
    """Cria novo pipeline."""
    pipeline = IntegrationPipeline(
        user_id=user_id,
        organization_id=organization_id
    )
    _pipelines[pipeline.state.session_id] = pipeline
    return pipeline


def delete_pipeline(session_id: str) -> bool:
    """Remove pipeline do cache."""
    if session_id in _pipelines:
        del _pipelines[session_id]
        return True
    return False
