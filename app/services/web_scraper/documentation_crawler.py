"""
Documentation Crawler

Navega por páginas de documentação para encontrar todos os endpoints.
"""
import logging
import re
from typing import Any, Dict, List, Optional, Set
from urllib.parse import urlparse, urljoin

from app.services.web_scraper.playwright_engine import PlaywrightEngine
from app.services.web_scraper.content_extractor import (
    ContentExtractor,
    ExtractedDocumentation,
    ExtractedEndpoint
)

logger = logging.getLogger(__name__)


class DocumentationCrawler:
    """
    Crawler para sites de documentação de API.

    Features:
    - Respeita restrição de mesmo domínio
    - Detecta páginas de documentação de API
    - Deduplica endpoints
    - Limite de profundidade configurável
    """

    # Padrões que sugerem página de documentação de API
    DOC_URL_PATTERNS = [
        r'/api',
        r'/docs',
        r'/reference',
        r'/endpoints?',
        r'/resources?',
        r'/methods?',
        r'/v\d+/',
        r'/operations?',
        r'/paths?',
        r'/open-api',
        r'/swagger',
        r'/spec',
    ]

    # URLs para ignorar (usar patterns específicos para não excluir docs de API!)
    IGNORE_PATTERNS = [
        r'/login$',           # Só "/login" no final
        r'/login/',           # "/login/..."
        r'/signup',
        r'/register',
        r'/auth/callback',    # Callbacks de auth, mas NÃO "/reference/authentication"
        r'/auth/login',
        r'/auth/logout',
        r'/oauth/authorize',
        r'/oauth/callback',
        r'/oauth/token$',
        r'\.(css|js|png|jpg|jpeg|gif|svg|ico|woff|woff2|ttf|eot)$',
        r'/search$',
        r'/changelog$',
        r'/blog/',
        r'/news/',
        r'/pricing$',
        r'/contact$',
        r'/support$',
        r'/help$',
        r'/faq$',
        r'/terms$',
        r'/privacy$',
    ]

    def __init__(
        self,
        engine: PlaywrightEngine,
        extractor: ContentExtractor,
        max_pages: int = 20,
        same_domain_only: bool = True
    ):
        """
        Inicializa o crawler.

        Args:
            engine: PlaywrightEngine para renderização
            extractor: ContentExtractor para extração
            max_pages: Máximo de páginas para crawl
            same_domain_only: Restringir ao mesmo domínio
        """
        self.engine = engine
        self.extractor = extractor
        self.max_pages = max_pages
        self.same_domain_only = same_domain_only
        self._visited: Set[str] = set()

    async def crawl(
        self,
        start_url: str,
        depth: int = 2
    ) -> List[ExtractedDocumentation]:
        """
        Crawl documentação a partir de uma URL.

        Args:
            start_url: URL inicial
            depth: Profundidade máxima de crawl

        Returns:
            Lista de ExtractedDocumentation de todas as páginas
        """
        self._visited.clear()
        results = []

        base_domain = urlparse(start_url).netloc

        logger.info(f"🕷️ Iniciando crawl: {start_url} (depth={depth}, max={self.max_pages})")

        await self._crawl_recursive(
            url=start_url,
            base_domain=base_domain,
            depth=depth,
            results=results
        )

        logger.info(f"🕷️ Crawl concluído: {len(results)} páginas, {len(self._visited)} visitadas")
        return results

    async def _crawl_recursive(
        self,
        url: str,
        base_domain: str,
        depth: int,
        results: List[ExtractedDocumentation]
    ) -> None:
        """Implementação recursiva do crawling."""
        # Verificar limites
        if depth <= 0:
            return
        if len(self._visited) >= self.max_pages:
            logger.info(f"⚠️ Limite de páginas atingido ({self.max_pages})")
            return

        # Normalizar e verificar URL
        normalized_url = self._normalize_url(url)
        if normalized_url in self._visited:
            return

        # Verificar se deve ignorar
        if self._should_ignore(normalized_url):
            return

        # Verificar restrição de domínio
        if self.same_domain_only:
            if urlparse(normalized_url).netloc != base_domain:
                return

        self._visited.add(normalized_url)
        logger.info(f"📄 Crawling: {normalized_url} (depth={depth}, visited={len(self._visited)})")

        # Buscar página
        page_result = await self.engine.fetch_rendered_html(normalized_url)
        if not page_result["success"]:
            logger.warning(f"⚠️ Falha ao buscar {normalized_url}: {page_result.get('error')}")
            return

        # Extrair conteúdo
        try:
            doc = self.extractor.extract_api_content(
                page_result["html"],
                page_result["url"]
            )

            # Adicionar se tem endpoints ou parece doc de API
            if doc.endpoints or self._is_api_doc_page(normalized_url, doc.raw_markdown):
                results.append(doc)
                logger.info(f"✅ {len(doc.endpoints)} endpoints em {normalized_url}")
        except Exception as e:
            logger.error(f"❌ Falha ao extrair conteúdo de {normalized_url}: {e}")
            return

        # Encontrar links para crawl
        if depth > 1:
            links = await self.engine.extract_links(normalized_url)
            api_links = self._filter_api_links(links, base_domain)

            logger.debug(f"🔗 {len(api_links)} links de API encontrados em {normalized_url}")

            for link in api_links[:15]:  # Limitar links por página
                await self._crawl_recursive(
                    url=link,
                    base_domain=base_domain,
                    depth=depth - 1,
                    results=results
                )

    def _normalize_url(self, url: str) -> str:
        """Normaliza URL para deduplicação."""
        # Remover fragmento
        url = url.split('#')[0]
        # Remover query string (opcional - pode querer manter para algumas APIs)
        url = url.split('?')[0]
        # Remover trailing slash
        url = url.rstrip('/')
        return url

    def _should_ignore(self, url: str) -> bool:
        """Verifica se URL deve ser ignorada."""
        url_lower = url.lower()
        for pattern in self.IGNORE_PATTERNS:
            if re.search(pattern, url_lower, re.IGNORECASE):
                return True
        return False

    def _is_api_doc_page(self, url: str, content: str) -> bool:
        """Verifica se URL/conteúdo sugere documentação de API."""
        # Verificar padrões de URL
        for pattern in self.DOC_URL_PATTERNS:
            if re.search(pattern, url, re.IGNORECASE):
                return True

        # Verificar keywords no conteúdo
        api_keywords = ['endpoint', 'api', 'request', 'response', 'parameter',
                        'authentication', 'http', 'get', 'post', 'put', 'delete']
        content_lower = content.lower()
        keyword_count = sum(1 for kw in api_keywords if kw in content_lower)

        return keyword_count >= 4

    def _filter_api_links(self, links: List[str], base_domain: str) -> List[str]:
        """Filtra links para prováveis páginas de documentação de API."""
        filtered = []

        for link in links:
            # Pular links não-HTTP
            if not link.startswith('http'):
                continue

            # Verificar domínio se necessário
            if self.same_domain_only:
                if urlparse(link).netloc != base_domain:
                    continue

            # Verificar se deve ignorar
            if self._should_ignore(link):
                continue

            # Verificar padrões de URL de API
            is_api_link = False
            for pattern in self.DOC_URL_PATTERNS:
                if re.search(pattern, link, re.IGNORECASE):
                    is_api_link = True
                    break

            if is_api_link:
                filtered.append(link)

        return filtered

    def merge_documentation(
        self,
        docs: List[ExtractedDocumentation]
    ) -> ExtractedDocumentation:
        """
        Mescla múltiplas páginas de documentação em uma.

        Args:
            docs: Lista de documentação extraída

        Returns:
            ExtractedDocumentation mesclado
        """
        if not docs:
            return ExtractedDocumentation(
                title="API Documentation",
                description=None,
                base_url=None,
                authentication_info=None,
                endpoints=[],
                raw_markdown="",
                source_url=""
            )

        # Usar primeira doc como base
        base = docs[0]

        # Mesclar endpoints (deduplicar por method+path)
        seen_endpoints: Set[str] = set()
        all_endpoints: List[ExtractedEndpoint] = []

        for doc in docs:
            for endpoint in doc.endpoints:
                key = f"{endpoint.method} {endpoint.path}"
                if key not in seen_endpoints:
                    seen_endpoints.add(key)
                    all_endpoints.append(endpoint)

        # Mesclar conteúdo markdown
        all_markdown = "\n\n---\n\n".join(doc.raw_markdown for doc in docs if doc.raw_markdown)

        # Encontrar auth info de qualquer doc
        auth_info = None
        for doc in docs:
            if doc.authentication_info:
                auth_info = doc.authentication_info
                break

        # Encontrar base_url mais específica
        base_url = None
        for doc in docs:
            if doc.base_url:
                # Preferir URLs com /api ou /v
                if '/api' in doc.base_url or '/v' in doc.base_url:
                    base_url = doc.base_url
                    break
                if not base_url:
                    base_url = doc.base_url

        # Melhor descrição
        description = None
        for doc in docs:
            if doc.description and len(doc.description) > 50:
                description = doc.description
                break

        logger.info(f"📦 Mesclado: {len(all_endpoints)} endpoints únicos de {len(docs)} páginas")

        return ExtractedDocumentation(
            title=base.title,
            description=description or base.description,
            base_url=base_url or base.base_url,
            authentication_info=auth_info,
            endpoints=all_endpoints,
            raw_markdown=all_markdown,
            source_url=base.source_url
        )

    def get_stats(self) -> Dict[str, Any]:
        """Retorna estatísticas do crawl."""
        return {
            "pages_visited": len(self._visited),
            "max_pages": self.max_pages,
            "visited_urls": list(self._visited)
        }
