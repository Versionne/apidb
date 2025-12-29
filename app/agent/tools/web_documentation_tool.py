"""
Web Documentation Scraping Tool

Ferramenta LangChain para extrair informações de API de páginas de documentação.
"""
import json
import logging
import os
from typing import Any, Dict, List, Optional
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

# Flag para habilitar/desabilitar validação de endpoints com IA
AI_ENDPOINT_VALIDATION_ENABLED = os.environ.get("AI_ENDPOINT_VALIDATION_ENABLED", "true").lower() == "true"

# Instância global do engine (singleton para eficiência)
_playwright_engine = None

# Campos obrigatórios para OpenAPI
REQUIRED_FIELDS = {
    "base_url": "Base URL da API",
    "auth_mode": "Tipo de autenticação",
    "endpoints": "Pelo menos 1 endpoint"
}


async def _get_engine():
    """Obtém ou cria singleton do PlaywrightEngine."""
    global _playwright_engine
    if _playwright_engine is None:
        from app.services.web_scraper.playwright_engine import PlaywrightEngine
        _playwright_engine = PlaywrightEngine(headless=True, timeout=60000)
    return _playwright_engine


def _validate_extracted_data(doc) -> Dict[str, Any]:
    """
    Valida campos obrigatórios extraídos.

    Args:
        doc: ExtractedDocumentation

    Returns:
        Dict com valid, missing_fields e message
    """
    missing = []

    if not doc.base_url:
        missing.append("base_url")
    if not doc.authentication_info:
        missing.append("auth_mode")
    if not doc.endpoints:
        missing.append("endpoints")

    return {
        "valid": len(missing) == 0,
        "missing_fields": missing,
        "message": _build_missing_fields_message(doc, missing) if missing else None
    }


def _build_missing_fields_message(doc, missing: List[str]) -> str:
    """
    Constrói mensagem sobre campos obrigatórios faltantes.

    Args:
        doc: ExtractedDocumentation
        missing: Lista de campos faltantes

    Returns:
        Mensagem formatada
    """
    missing_items = []
    for field in missing:
        missing_items.append(f"- ❌ **{REQUIRED_FIELDS.get(field, field)}**")

    found_items = []
    if doc.base_url:
        found_items.append(f"- ✅ **Base URL:** {doc.base_url}")
    if doc.authentication_info:
        auth_preview = doc.authentication_info[:100] + "..." if len(doc.authentication_info) > 100 else doc.authentication_info
        found_items.append(f"- ✅ **Autenticação:** {auth_preview}")
    if doc.endpoints:
        found_items.append(f"- ✅ **Endpoints:** {len(doc.endpoints)} encontrados")

    return f"""
⚠️ **Algumas Informações Não Foram Detectadas**

**Não consegui encontrar automaticamente:**
{chr(10).join(missing_items)}

**Informações encontradas:**
{chr(10).join(found_items) if found_items else "- Nenhuma informação adicional detectada"}

**Como posso te ajudar:**
1. Me forneça as informações faltantes diretamente
2. Me envie outro link da documentação para eu explorar
3. Posso salvar com o que temos e você completa depois

Qual opção prefere?
"""


async def _validate_endpoints_with_ai(doc, raw_markdown: str) -> None:
    """
    Valida endpoints extraídos usando IA para remover alucinações.

    A IA analisa os endpoints contra o conteúdo real da página e:
    - Remove endpoints que não existem na documentação
    - Corrige paths mal formatados (títulos convertidos em paths)
    - Adiciona endpoints que foram ignorados incorretamente

    Args:
        doc: ExtractedDocumentation (modificado in-place)
        raw_markdown: Conteúdo markdown da página para referência
    """
    if not AI_ENDPOINT_VALIDATION_ENABLED:
        logger.info("🔍 Validação de endpoints com IA desabilitada")
        return

    if not doc.endpoints:
        return

    try:
        from pathlib import Path
        from openai import AsyncOpenAI
        from app.configs.settings import llm_settings
        from app.utils.prompt_loader import PromptLoader

        logger.info(f"🤖 Validando {len(doc.endpoints)} endpoints com IA...")

        # Carregar prompt do arquivo
        prompts_dir = Path(__file__).parent.parent / "prompts"
        prompt_loader = PromptLoader(prompts_dir=prompts_dir)

        # Preparar lista de endpoints para validação
        endpoints_list = []
        for i, ep in enumerate(doc.endpoints):
            endpoints_list.append(f"{i+1}. {ep.method} {ep.path}")
        endpoints_text = "\n".join(endpoints_list)

        # Limitar o markdown para não exceder contexto
        markdown_preview = raw_markdown[:15000] if len(raw_markdown) > 15000 else raw_markdown

        # Formatar prompt com variáveis
        prompt = prompt_loader.format(
            "endpoint_validation_prompt",
            markdown_content=markdown_preview,
            endpoints_list=endpoints_text
        )

        client = AsyncOpenAI(api_key=llm_settings.openai_api_key)

        response = await client.chat.completions.create(
            model=llm_settings.openai_model or "gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=2000
        )

        result_text = response.choices[0].message.content.strip()

        # Limpar markdown do JSON se presente
        if result_text.startswith("```"):
            result_text = result_text.split("```")[1]
            if result_text.startswith("json"):
                result_text = result_text[4:]
        result_text = result_text.strip()

        result = json.loads(result_text)

        # Log das mudanças
        removed = result.get("removed_endpoints", [])
        added = result.get("added_endpoints", [])
        valid = result.get("valid_endpoints", [])

        if removed:
            logger.info(f"🗑️ IA removeu {len(removed)} endpoints inválidos:")
            for ep in removed:
                logger.info(f"   - {ep.get('method')} {ep.get('path')}: {ep.get('reason')}")

        if added:
            logger.info(f"➕ IA adicionou {len(added)} endpoints ignorados:")
            for ep in added:
                logger.info(f"   + {ep.get('method')} {ep.get('path')}: {ep.get('reason')}")

        # Reconstruir lista de endpoints
        if valid:
            from app.services.web_scraper.content_extractor import ExtractedEndpoint

            new_endpoints = []
            for ep_data in valid:
                new_endpoints.append(ExtractedEndpoint(
                    method=ep_data.get("method", "GET"),
                    path=ep_data.get("path", ""),
                    summary=ep_data.get("summary", f"{ep_data.get('method')} {ep_data.get('path')}")
                ))

            # Adicionar endpoints que a IA identificou como faltantes
            for ep_data in added:
                new_endpoints.append(ExtractedEndpoint(
                    method=ep_data.get("method", "GET"),
                    path=ep_data.get("path", ""),
                    summary=ep_data.get("summary", f"{ep_data.get('method')} {ep_data.get('path')}")
                ))

            # Atualizar doc in-place
            doc.endpoints.clear()
            doc.endpoints.extend(new_endpoints)

            logger.info(f"✅ Validação concluída: {len(new_endpoints)} endpoints válidos")

    except json.JSONDecodeError as e:
        logger.warning(f"⚠️ Falha ao parsear resposta da IA: {e}")
        # Manter endpoints originais em caso de erro
    except Exception as e:
        logger.warning(f"⚠️ Erro na validação com IA (mantendo originais): {e}")
        # Manter endpoints originais em caso de erro


class WebDocumentationInput(BaseModel):
    """Schema para ferramenta de scraping de documentação web."""
    url: str = Field(
        description="URL da página de documentação da API para fazer scraping"
    )
    crawl_depth: int = Field(
        default=1,
        ge=1,
        le=3,
        description="Quantos níveis de links seguir (1-3). Use 1 para página única, 2+ para docs multi-página."
    )
    max_pages: int = Field(
        default=10,
        ge=1,
        le=50,
        description="Número máximo de páginas para processar"
    )
    output_format: str = Field(
        default="summary",
        description="Formato de saída: 'summary' (resumo estruturado), 'markdown' (markdown raw), 'openapi' (JSON OpenAPI)"
    )
    session_id: Optional[str] = Field(
        default=None,
        description="ID da sessão para adicionar endpoints ao builder conversacional existente (opcional)"
    )


async def web_documentation_tool(
    url: str,
    crawl_depth: int = 1,
    max_pages: int = 10,
    output_format: str = "summary",
    session_id: Optional[str] = None
) -> str:
    """
    Faz scraping de documentação de API de qualquer página web, incluindo SPAs.

    Esta ferramenta usa Playwright para renderizar páginas de documentação
    baseadas em JavaScript e extrair informações de endpoints de API.

    Args:
        url: URL da página de documentação
        crawl_depth: Quantos níveis de links seguir (1-3)
        max_pages: Máximo de páginas para processar
        output_format: 'summary', 'markdown', ou 'openapi'
        session_id: ID da sessão opcional para integração com builder conversacional

    Returns:
        Conteúdo da documentação formatado baseado em output_format
    """
    try:
        logger.info(f"🌐 Scraping documentação: {url}")
        logger.info(f"   Depth: {crawl_depth}, Max pages: {max_pages}, Format: {output_format}")

        # Importar componentes
        from app.services.web_scraper.playwright_engine import PlaywrightEngine
        from app.services.web_scraper.content_extractor import ContentExtractor
        from app.services.web_scraper.documentation_crawler import DocumentationCrawler

        # Obter engine
        engine = await _get_engine()
        extractor = ContentExtractor()
        crawler = DocumentationCrawler(
            engine=engine,
            extractor=extractor,
            max_pages=max_pages
        )

        # Crawl documentação
        docs = await crawler.crawl(url, depth=crawl_depth)

        if not docs:
            return f"""
❌ **Não consegui extrair informações**

Não foi possível extrair conteúdo de: {url}

**Possíveis razões:**
- Página requer autenticação/login
- Conteúdo carrega dinamicamente após delay maior
- Estrutura da página não reconhecida como documentação de API

**Como posso te ajudar:**
1. Me envie outro link mais específico da documentação de API
2. Se tiver um arquivo OpenAPI/Swagger (.json ou .yaml), cole o link
3. Me forneça os endpoints manualmente (método, path, descrição)
"""

        # Mesclar toda documentação
        merged = crawler.merge_documentation(docs)

        # Validar endpoints com IA (remove alucinações, adiciona endpoints ignorados)
        await _validate_endpoints_with_ai(merged, merged.raw_markdown)

        # Validar campos obrigatórios
        validation = _validate_extracted_data(merged)

        # Formatar saída baseado no formato solicitado
        if output_format == "markdown":
            return _format_markdown_output(merged, validation)
        elif output_format == "openapi":
            return await _format_openapi_output(merged, session_id, validation)
        else:  # summary
            return _format_summary_output(merged, validation, crawler.get_stats())

    except Exception as e:
        logger.exception(f"Scraping de documentação web falhou: {e}")
        return f"""
❌ **Não consegui acessar a documentação**

Ocorreu um problema ao acessar: {url}

**Como posso te ajudar:**
1. Verifique se o link está correto e acessível
2. Me envie um link mais específico da documentação de API
3. Se tiver arquivo OpenAPI/Swagger, cole o link direto
4. Posso te ajudar a criar a integração manualmente
"""


def _format_summary_output(doc, validation: Dict, stats: Dict) -> str:
    """Formata documentação como resumo estruturado."""
    # Formatar endpoints
    endpoints_text = ""
    if doc.endpoints:
        endpoints_list = []
        for ep in doc.endpoints[:25]:  # Limitar aos primeiros 25
            line = f"- **{ep.method}** `{ep.path}`"
            if ep.summary:
                line += f" - {ep.summary}"
            endpoints_list.append(line)
        endpoints_text = "\n".join(endpoints_list)

        if len(doc.endpoints) > 25:
            endpoints_text += f"\n\n_... e mais {len(doc.endpoints) - 25} endpoints_"
    else:
        endpoints_text = "_Nenhum endpoint detectado_"

    # Seção de validação
    validation_section = ""
    if not validation["valid"]:
        validation_section = f"\n\n---\n\n{validation['message']}"

    return f"""
✅ **Documentação Extraída com Sucesso**

**Título:** {doc.title}
**Fonte:** {doc.source_url}
**Base URL:** {doc.base_url or 'Não detectada - necessário fornecer manualmente'}

**Descrição:**
{doc.description or 'Nenhuma descrição encontrada'}

**Autenticação:**
{doc.authentication_info or 'Não detectada - necessário especificar manualmente'}

**Endpoints Encontrados ({len(doc.endpoints)}):**
{endpoints_text}

**Estatísticas do Crawl:**
- Páginas visitadas: {stats.get('pages_visited', 1)}
- Máximo configurado: {stats.get('max_pages', 10)}
{validation_section}

---

**Próximos Passos:**
1. Revise os endpoints detectados acima
2. Se endpoints estão faltando, me avise e posso:
   - Explorar mais páginas da documentação
   - Você pode me passar um link mais específico
3. Se os dados estiverem corretos, posso salvar a integração
4. Posso te ajudar a complementar informações manualmente se necessário
"""


def _format_markdown_output(doc, validation: Dict) -> str:
    """Formata documentação como markdown raw."""
    validation_section = ""
    if not validation["valid"]:
        validation_section = f"\n\n---\n\n{validation['message']}"

    content_preview = doc.raw_markdown[:12000] if doc.raw_markdown else "Nenhum conteúdo extraído"
    truncated_msg = "\n\n_[Conteúdo truncado - documentação completa é maior]_" if len(doc.raw_markdown) > 12000 else ""

    return f"""
📄 **Conteúdo Raw da Documentação**

**Título:** {doc.title}
**Fonte:** {doc.source_url}
{validation_section}

---

{content_preview}{truncated_msg}
"""


async def _format_openapi_output(doc, session_id: Optional[str], validation: Dict) -> str:
    """Formata documentação como estrutura JSON OpenAPI."""

    # Construir estrutura OpenAPI básica
    openapi_spec = {
        "openapi": "3.0.0",
        "info": {
            "title": doc.title,
            "description": doc.description or "API extraída de documentação",
            "version": "1.0.0"
        },
        "servers": [
            {"url": doc.base_url or "https://api.example.com"}
        ] if doc.base_url else [],
        "paths": {},
        "components": {
            "securitySchemes": {}
        }
    }

    # Adicionar endpoints
    for ep in doc.endpoints:
        if ep.path not in openapi_spec["paths"]:
            openapi_spec["paths"][ep.path] = {}

        openapi_spec["paths"][ep.path][ep.method.lower()] = {
            "summary": ep.summary or f"{ep.method} {ep.path}",
            "description": ep.description or (ep.raw_text[:200] if ep.raw_text else ""),
            "responses": {
                "200": {
                    "description": "Resposta de sucesso"
                }
            }
        }

    # Adicionar auth se detectada
    if doc.authentication_info:
        auth_lower = doc.authentication_info.lower()
        if "bearer" in auth_lower or "token" in auth_lower:
            openapi_spec["components"]["securitySchemes"]["BearerAuth"] = {
                "type": "http",
                "scheme": "bearer"
            }
            openapi_spec["security"] = [{"BearerAuth": []}]
        elif "api key" in auth_lower or "apikey" in auth_lower:
            openapi_spec["components"]["securitySchemes"]["ApiKeyAuth"] = {
                "type": "apiKey",
                "in": "header",
                "name": "X-API-Key"
            }
            openapi_spec["security"] = [{"ApiKeyAuth": []}]
        elif "oauth" in auth_lower:
            openapi_spec["components"]["securitySchemes"]["OAuth2"] = {
                "type": "oauth2",
                "flows": {
                    "authorizationCode": {
                        "authorizationUrl": "https://example.com/oauth/authorize",
                        "tokenUrl": "https://example.com/oauth/token",
                        "scopes": {}
                    }
                }
            }
            openapi_spec["security"] = [{"OAuth2": []}]

    # Se session_id fornecido, integrar com builder conversacional
    if session_id:
        try:
            from app.agent.tools.conversational_openapi_tool import get_session_builder
            from app.agent.core.openapi_builder import OpenAPIEndpoint, HTTPMethod

            builder_wrapper = get_session_builder(session_id)
            if builder_wrapper:
                # Adicionar endpoints ao builder existente
                added_count = 0
                added_paths = set()
                for ep in doc.endpoints:
                    try:
                        # Evitar duplicados
                        endpoint_key = f"{ep.method.upper()}:{ep.path}"
                        if endpoint_key in added_paths:
                            continue
                        added_paths.add(endpoint_key)

                        # Converter método para enum
                        try:
                            http_method = HTTPMethod(ep.method.lower())
                        except ValueError:
                            http_method = HTTPMethod.GET

                        # Criar e adicionar endpoint
                        endpoint = OpenAPIEndpoint(
                            path=ep.path,
                            method=http_method,
                            summary=ep.summary or f"{ep.method.upper()} {ep.path}",
                            description=ep.description or ""
                        )
                        builder_wrapper.builder.add_endpoint(endpoint)
                        added_count += 1
                    except Exception as e:
                        logger.warning(f"Falha ao adicionar endpoint {ep.method} {ep.path}: {e}")

                return f"""
✅ **Spec OpenAPI Gerada e Adicionada à Sessão**

**Sessão:** {session_id}
**Endpoints Adicionados:** {added_count}

Os endpoints extraídos foram adicionados à sua sessão existente do builder OpenAPI.
Use `conversational_openapi action="status"` para ver a spec atual.
"""
        except Exception as e:
            logger.warning(f"Falha ao integrar com sessão {session_id}: {e}")

    # Seção de validação
    validation_section = ""
    if not validation["valid"]:
        validation_section = f"\n{validation['message']}"

    # Salvar spec em cache para uso posterior via openapi_integration
    # Isso evita que o agente precise reconstruir o JSON manualmente
    from app.agent.tools.conversational_openapi_tool import get_or_create_session_builder, save_session_builder

    # Gerar session_id único para esta extração
    import uuid
    scrape_session_id = f"scrape_{uuid.uuid4().hex[:8]}"

    # Criar builder e popular com a spec
    builder_wrapper = get_or_create_session_builder(scrape_session_id)
    builder = builder_wrapper.builder

    # Popular builder com dados extraídos
    builder.spec["info"]["title"] = doc.title or "API Extraída"
    builder.spec["info"]["description"] = doc.description or "API extraída de documentação"
    if doc.base_url:
        builder.spec["servers"] = [{"url": doc.base_url}]

    # Adicionar endpoints
    from app.agent.core.openapi_builder import OpenAPIEndpoint, HTTPMethod

    added_paths = set()  # Para evitar duplicados
    for ep in doc.endpoints:
        try:
            # Criar chave única: path + method
            endpoint_key = f"{ep.method.upper()}:{ep.path}"
            if endpoint_key in added_paths:
                logger.warning(f"Endpoint duplicado ignorado: {endpoint_key}")
                continue
            added_paths.add(endpoint_key)

            # Converter método para enum
            method_upper = ep.method.upper()
            try:
                http_method = HTTPMethod(method_upper.lower())
            except ValueError:
                http_method = HTTPMethod.GET  # Fallback para GET

            # Criar objeto OpenAPIEndpoint
            endpoint = OpenAPIEndpoint(
                path=ep.path,
                method=http_method,
                summary=ep.summary or f"{method_upper} {ep.path}",
                description=ep.description or ""
            )
            builder.add_endpoint(endpoint)
            logger.info(f"✅ Endpoint adicionado: {method_upper} {ep.path}")
        except Exception as e:
            logger.warning(f"Falha ao adicionar endpoint {ep.method} {ep.path}: {e}")

    # Adicionar auth
    if doc.authentication_info:
        auth_lower = doc.authentication_info.lower()
        if "bearer" in auth_lower or "token" in auth_lower:
            builder.spec["components"]["securitySchemes"]["BearerAuth"] = {
                "type": "http", "scheme": "bearer"
            }
        elif "api key" in auth_lower or "apikey" in auth_lower:
            builder.spec["components"]["securitySchemes"]["ApiKeyAuth"] = {
                "type": "apiKey", "in": "header", "name": "X-API-Key"
            }
        elif "oauth" in auth_lower:
            builder.spec["components"]["securitySchemes"]["OAuth2"] = {
                "type": "oauth2",
                "flows": {"authorizationCode": {
                    "authorizationUrl": "https://example.com/oauth/authorize",
                    "tokenUrl": "https://example.com/oauth/token",
                    "scopes": {}
                }}
            }

    save_session_builder(scrape_session_id, builder_wrapper)
    logger.info(f"✅ SCRAPING COMPLETO - Sessão {scrape_session_id} salva com {len(doc.endpoints)} endpoints")

    # Detectar se a base_url parece ser de desenvolvimento/mock
    base_url_warning = ""
    detected_base_url = doc.base_url or ""
    suspicious_patterns = ["_mock", "localhost", "127.0.0.1", "staging", "dev.", "sandbox", "test."]
    is_suspicious_url = any(pattern in detected_base_url.lower() for pattern in suspicious_patterns)

    if is_suspicious_url:
        base_url_warning = f"""
⚠️ **ATENÇÃO:** A URL base detectada parece ser de ambiente de desenvolvimento/mock:
`{detected_base_url}`

**IMPORTANTE:** Pergunte ao usuário qual é a URL base REAL da API em produção antes de salvar."""
    elif not detected_base_url:
        base_url_warning = """
⚠️ **URL Base não detectada:** Pergunte ao usuário qual é a URL base da API."""

    # Retornar dados extraídos com session_id em formato que o LLM vai capturar
    return f"""📋 **Documentação Extraída com Sucesso**

**Endpoints Encontrados:** {len(doc.endpoints)}
**Base URL Detectada:** {doc.base_url or 'Não detectada'}
**Autenticação Detectada:** {doc.authentication_info or 'Não detectada'}
{base_url_warning}
{validation_section}

**Endpoints Extraídos ({len(doc.endpoints)} total):**
```
{chr(10).join([f"{i+1:2d}. {ep.method:6s} {ep.path}" for i, ep in enumerate(doc.endpoints)])}
```
⚠️ IMPORTANTE: São EXATAMENTE {len(doc.endpoints)} endpoints. Ao apresentar ao usuário, liste TODOS usando a numeração acima.

<scraping_result>
session_id={scrape_session_id}
endpoints_count={len(doc.endpoints)}
base_url={doc.base_url or 'NOT_DETECTED'}
auth={doc.authentication_info or 'NOT_DETECTED'}
status=SUCCESS
</scraping_result>

IMPORTANTE: Para salvar esta integração, use EXATAMENTE este session_id: {scrape_session_id}
"""


# Criar StructuredTool
WebDocumentationTool = StructuredTool.from_function(
    func=web_documentation_tool,
    name="scrape_web_documentation",
    coroutine=web_documentation_tool,
    description="""
    Faz scraping de documentação de API de qualquer página web, incluindo páginas renderizadas com JavaScript (SPAs).

    **Quando Usar:**
    - Usuário fornece URL de documentação que NÃO é arquivo OpenAPI/Swagger direto
    - A documentação está em uma página HTML ao invés de .json ou .yaml
    - Páginas que requerem JavaScript para renderizar (como developers.contaazul.com)

    **O Que Faz:**
    1. Renderiza a página com browser completo (trata JavaScript)
    2. Extrai endpoints de API, informações de autenticação e base URLs
    3. Pode navegar por múltiplas páginas para encontrar todos endpoints
    4. Retorna resumo estruturado ou JSON OpenAPI
    5. Valida campos obrigatórios e avisa sobre informações faltantes

    **Parâmetros:**
    - `url`: URL da página de documentação (obrigatório)
    - `crawl_depth`: 1-3, quantos níveis de links seguir (padrão: 1)
    - `max_pages`: Máximo de páginas para processar (padrão: 10)
    - `output_format`: 'summary', 'markdown', ou 'openapi' (padrão: 'summary')
    - `session_id`: Opcional - adicionar endpoints à sessão existente do builder conversacional

    **Exemplos:**

    1. Página única de documentação:
       scrape_web_documentation(url="https://developers.example.com/api/products")

    2. Documentação multi-página:
       scrape_web_documentation(
           url="https://developers.example.com/docs/api",
           crawl_depth=2,
           max_pages=20
       )

    3. Gerar JSON OpenAPI:
       scrape_web_documentation(
           url="https://developers.example.com/reference",
           output_format="openapi"
       )

    **Limitações:**
    - Não consegue acessar páginas que requerem autenticação/login
    - Pode não detectar todos endpoints se usam formatação não-padrão
    - Melhores resultados com documentação bem estruturada

    **Após Scraping:**
    - Se campos obrigatórios estiverem faltando, pergunte ao usuário
    - Você pode refinar a especificação conversando com o usuário
    - Se o usuário tiver arquivo OpenAPI, pode processar diretamente
    """,
    args_schema=WebDocumentationInput,
)


async def cleanup_engine():
    """Limpa recursos do browser. Chamar no shutdown da aplicação."""
    global _playwright_engine
    if _playwright_engine:
        await _playwright_engine.close()
        _playwright_engine = None
