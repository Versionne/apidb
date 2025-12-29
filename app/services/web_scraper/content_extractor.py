"""
Content Extractor

Converte HTML em texto estruturado para parsing de documentação de API.
"""
import logging
import re
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from urllib.parse import urlparse

logger = logging.getLogger(__name__)


@dataclass
class ExtractedEndpoint:
    """Representa um endpoint de API extraído."""
    method: str  # GET, POST, PUT, DELETE, etc.
    path: str
    summary: Optional[str] = None
    description: Optional[str] = None
    parameters: List[Dict[str, Any]] = field(default_factory=list)
    request_body: Optional[Dict[str, Any]] = None
    responses: List[Dict[str, Any]] = field(default_factory=list)
    authentication: Optional[str] = None
    examples: List[Dict[str, Any]] = field(default_factory=list)
    raw_text: str = ""


@dataclass
class ExtractedDocumentation:
    """Representa conteúdo de documentação extraído."""
    title: str
    description: Optional[str]
    base_url: Optional[str]
    authentication_info: Optional[str]
    endpoints: List[ExtractedEndpoint]
    raw_markdown: str
    source_url: str


class ContentExtractor:
    """
    Extrai informações de API estruturadas de conteúdo HTML.

    Usa múltiplas estratégias:
    1. Conversão HTML para Markdown
    2. Detecção de endpoints baseada em padrões
    3. Identificação de seções semânticas
    """

    # Métodos HTTP comuns
    HTTP_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]

    # Padrões regex para detecção de endpoints
    ENDPOINT_PATTERNS = [
        # "GET /api/v1/users" ou "GET: /api/v1/users"
        r'\b(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)[:\s]+(/[a-zA-Z0-9/_\-\{\}\.\:]+)',
        # "Method: GET, Path: /users"
        r'(?:Method|HTTP Method|Método)[:\s]*(GET|POST|PUT|PATCH|DELETE)\s*[,\-\|]?\s*(?:Path|Endpoint|URL|Rota)[:\s]*(/[a-zA-Z0-9/_\-\{\}\.\:]+)',
        # "/api/users [GET]" ou "/api/users (GET)"
        r'(/[a-zA-Z0-9/_\-\{\}\.\:]+)\s*[\[\(](GET|POST|PUT|PATCH|DELETE)[\]\)]',
        # Formato de tabela: | GET | /users |
        r'\|\s*(GET|POST|PUT|PATCH|DELETE)\s*\|\s*(/[a-zA-Z0-9/_\-\{\}\.\:]+)\s*\|',
    ]

    # Padrões para detectar autenticação (ordem de prioridade)
    AUTH_PATTERNS = [
        (r'bearerauth', 'Bearer Token'),
        (r'bearer\s*auth', 'Bearer Token'),
        (r'authorization\s*:\s*bearer', 'Bearer Token'),
        (r'bearer\s+token', 'Bearer Token'),
        (r'-H\s*[\'"]Authorization:\s*Bearer', 'Bearer Token'),
        (r'oauth\s*2?\.?0?', 'OAuth2'),
        (r'api[\s\-_]?key', 'API Key'),
        (r'basic\s+auth', 'Basic Auth'),
        (r'jwt', 'JWT'),
        (r'x-api-key', 'API Key (Header)'),
    ]

    def __init__(self):
        self._html2text = None
        self._soup_class = None

    def _get_html2text(self):
        """Lazy load do html2text."""
        if self._html2text is None:
            import html2text
            self._html2text = html2text.HTML2Text()
            self._html2text.ignore_links = False
            self._html2text.ignore_images = True
            self._html2text.body_width = 0  # Sem quebra de linha
            self._html2text.ignore_emphasis = False
        return self._html2text

    def _get_soup(self, html: str):
        """Cria instância BeautifulSoup."""
        from bs4 import BeautifulSoup
        return BeautifulSoup(html, 'html.parser')

    def html_to_markdown(self, html: str) -> str:
        """
        Converte HTML para markdown limpo.

        Args:
            html: String HTML raw

        Returns:
            Texto formatado em markdown
        """
        try:
            h = self._get_html2text()
            markdown = h.handle(html)

            # Limpar espaços em branco excessivos
            markdown = re.sub(r'\n{3,}', '\n\n', markdown)
            markdown = re.sub(r' {2,}', ' ', markdown)

            return markdown.strip()
        except Exception as e:
            logger.error(f"Falha na conversão HTML para markdown: {e}")
            return html

    def extract_api_content(self, html: str, source_url: str) -> ExtractedDocumentation:
        """
        Extrai documentação de API do HTML.

        Args:
            html: String HTML raw
            source_url: URL original

        Returns:
            ExtractedDocumentation com conteúdo estruturado
        """
        soup = self._get_soup(html)

        # Extrair título
        title = self._extract_title(soup)

        # Extrair descrição
        description = self._extract_description(soup)

        # Extrair base URL da documentação
        base_url = self._extract_base_url(soup, source_url)

        # Extrair informações de autenticação
        auth_info = self._extract_auth_info(soup)

        # Converter para markdown para processamento de texto
        markdown = self.html_to_markdown(html)

        # Extrair endpoints usando múltiplas estratégias
        endpoints = self._extract_endpoints(soup, markdown)

        logger.info(f"📄 Extraído: {title} | {len(endpoints)} endpoints | Base: {base_url}")

        return ExtractedDocumentation(
            title=title,
            description=description,
            base_url=base_url,
            authentication_info=auth_info,
            endpoints=endpoints,
            raw_markdown=markdown,
            source_url=source_url
        )

    def _extract_title(self, soup) -> str:
        """Extrai título da página."""
        # Tentar meta title primeiro
        title_tag = soup.find('title')
        if title_tag:
            title = title_tag.get_text(strip=True)
            # Remover sufixos comuns
            title = re.sub(r'\s*[\|\-–]\s*.+$', '', title)
            if title:
                return title

        # Tentar h1
        h1 = soup.find('h1')
        if h1:
            return h1.get_text(strip=True)

        # Tentar og:title
        og_title = soup.find('meta', property='og:title')
        if og_title and og_title.get('content'):
            return og_title['content']

        return "API Documentation"

    def _extract_description(self, soup) -> Optional[str]:
        """Extrai descrição da API."""
        # Tentar meta description
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        if meta_desc and meta_desc.get('content'):
            return meta_desc['content']

        # Tentar og:description
        og_desc = soup.find('meta', property='og:description')
        if og_desc and og_desc.get('content'):
            return og_desc['content']

        # Tentar primeiro parágrafo substancial
        for p in soup.find_all('p')[:10]:
            text = p.get_text(strip=True)
            if len(text) > 50 and not text.startswith('Copyright'):
                return text[:500]

        return None

    def _extract_base_url(self, soup, source_url: str) -> Optional[str]:
        """Extrai base URL da documentação."""

        # ESTRATÉGIA 1: Procurar URLs de API em exemplos de cURL (mais confiável!)
        code_blocks = soup.find_all(['code', 'pre'])
        api_urls_from_curl = []

        for block in code_blocks:
            block_text = block.get_text()
            # Procurar URLs em comandos curl
            curl_urls = re.findall(r'curl[^\'\"]*[\'\"](https?://[^\'\"]+)[\'\""]', block_text, re.IGNORECASE)
            curl_urls += re.findall(r'curl\s+(?:-[^\s]+\s+)*\'?(https?://[^\s\'\"]+)', block_text, re.IGNORECASE)

            for url in curl_urls:
                # Filtrar URLs de mock/dev/docs
                if self._is_production_api_url(url):
                    api_urls_from_curl.append(url)

        # Se encontrou URLs em cURL, usar a primeira válida
        if api_urls_from_curl:
            base = self._extract_base_from_url(api_urls_from_curl[0])
            if base:
                logger.info(f"🎯 Base URL extraída de cURL: {base}")
                return base

        # ESTRATÉGIA 2: Procurar todas as URLs de API no HTML
        all_api_urls = re.findall(r'https?://api[a-zA-Z0-9\-\.]*\.[a-zA-Z0-9\-\.]+[^\s<>\"\']*', soup.get_text())

        for url in all_api_urls:
            if self._is_production_api_url(url):
                base = self._extract_base_from_url(url)
                if base:
                    logger.info(f"🎯 Base URL extraída do HTML: {base}")
                    return base

        # ESTRATÉGIA 3: Procurar padrões explícitos de base URL
        text = soup.get_text()
        patterns = [
            r'(?:Base URL|API URL|Endpoint|Server|Host)[:\s]*(https?://[^\s<>"\']+)',
            r'(?:URL base|URL da API)[:\s]*(https?://[^\s<>"\']+)',
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                url = match.group(1).rstrip('/')
                if self._is_production_api_url(url):
                    return url

        # ESTRATÉGIA 4: Inferir do source URL (último recurso)
        parsed = urlparse(source_url)
        domain = parsed.netloc
        if 'developers' in domain or 'docs' in domain:
            api_domain = re.sub(r'^(developers?|docs?)\.', 'api.', domain)
            if api_domain != domain:
                return f"{parsed.scheme}://{api_domain}"

        return f"{parsed.scheme}://{parsed.netloc}"

    def _is_production_api_url(self, url: str) -> bool:
        """Verifica se a URL parece ser de produção (não mock/dev)."""
        url_lower = url.lower()

        # Padrões que indicam ambiente de desenvolvimento/mock
        dev_patterns = ['_mock', 'mock.', 'localhost', '127.0.0.1',
                        'staging.', 'dev.', 'sandbox.', 'test.',
                        'developers.', 'docs.', 'documentation.']

        for pattern in dev_patterns:
            if pattern in url_lower:
                return False

        # Deve conter 'api' no domínio para ser considerada URL de API
        parsed = urlparse(url)
        if 'api' in parsed.netloc.lower():
            return True

        return False

    def _extract_base_from_url(self, url: str) -> Optional[str]:
        """Extrai a base URL de uma URL completa."""
        try:
            parsed = urlparse(url)
            # Retornar scheme + netloc + path até /v1 ou /v2
            path = parsed.path

            # Encontrar onde termina a base (antes de recursos específicos)
            version_match = re.search(r'(/v\d+)', path)
            if version_match:
                base_path = path[:version_match.end()]
            else:
                base_path = ''

            base_url = f"{parsed.scheme}://{parsed.netloc}{base_path}".rstrip('/')
            return base_url
        except Exception:
            return None

    def _extract_auth_info(self, soup) -> Optional[str]:
        """Extrai informações de autenticação."""
        # Buscar seções relacionadas a auth
        auth_keywords = ['authentication', 'authorization', 'autenticação', 'autorização',
                         'api key', 'oauth', 'bearer', 'token', 'credentials', 'credenciais']

        text = soup.get_text().lower()

        # Detectar tipo de auth
        detected_auth = None
        for pattern, auth_type in self.AUTH_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                detected_auth = auth_type
                break

        # Buscar seções de auth para mais contexto
        for header in soup.find_all(['h1', 'h2', 'h3', 'h4']):
            header_text = header.get_text().lower()
            if any(kw in header_text for kw in auth_keywords):
                # Obter conteúdo seguinte
                content = []
                for sibling in header.find_next_siblings()[:5]:
                    if sibling.name in ['h1', 'h2', 'h3', 'h4']:
                        break
                    sibling_text = sibling.get_text(strip=True)
                    if sibling_text:
                        content.append(sibling_text)
                if content:
                    auth_content = ' '.join(content)[:800]
                    if detected_auth:
                        return f"{detected_auth}: {auth_content}"
                    return auth_content

        return detected_auth

    def _extract_endpoints(self, soup, markdown: str) -> List[ExtractedEndpoint]:
        """
        Extrai endpoints usando múltiplas estratégias.

        Args:
            soup: Instância BeautifulSoup
            markdown: Texto markdown

        Returns:
            Lista de ExtractedEndpoint
        """
        endpoints = []
        seen = set()

        # Estratégia 1: Extração baseada em padrões do texto
        endpoints.extend(self._extract_endpoints_from_patterns(markdown, seen))

        # Estratégia 2: Procurar code blocks com comandos curl/httpie
        endpoints.extend(self._extract_endpoints_from_code_blocks(soup, seen))

        # Estratégia 3: Procurar tabelas de API estruturadas
        endpoints.extend(self._extract_endpoints_from_tables(soup, seen))

        # Estratégia 4: Procurar elementos com classes/IDs comuns de docs de API
        endpoints.extend(self._extract_endpoints_from_semantic_html(soup, seen))

        logger.info(f"🔍 {len(endpoints)} endpoints extraídos")
        return endpoints

    def _extract_endpoints_from_patterns(self, text: str, seen: set) -> List[ExtractedEndpoint]:
        """Extrai endpoints usando padrões regex."""
        endpoints = []

        for pattern in self.ENDPOINT_PATTERNS:
            matches = re.findall(pattern, text, re.IGNORECASE | re.MULTILINE)
            for match in matches:
                # Normalizar ordem (method, path)
                if len(match) == 2:
                    if match[0].upper() in self.HTTP_METHODS:
                        method, path = match[0].upper(), match[1]
                    else:
                        path, method = match[0], match[1].upper()
                else:
                    continue

                # Limpar path
                path = self._clean_path(path)
                if not path:
                    continue

                key = f"{method} {path}"
                if key not in seen:
                    seen.add(key)
                    endpoints.append(ExtractedEndpoint(
                        method=method,
                        path=path,
                        raw_text=self._find_context(text, path)
                    ))

        return endpoints

    def _extract_endpoints_from_code_blocks(self, soup, seen: set) -> List[ExtractedEndpoint]:
        """Extrai endpoints de blocos de código."""
        endpoints = []
        code_blocks = soup.find_all(['code', 'pre'])

        for block in code_blocks:
            text = block.get_text()

            # Parse comandos curl
            curl_patterns = [
                r'curl.*?-X\s*(GET|POST|PUT|PATCH|DELETE).*?(https?://[^\s"\']+)',
                r'curl.*?(https?://[^\s"\']+).*?-X\s*(GET|POST|PUT|PATCH|DELETE)',
                r'curl\s+(https?://[^\s"\']+)',  # curl sem -X (default GET)
            ]

            for pattern in curl_patterns:
                matches = re.findall(pattern, text, re.IGNORECASE | re.DOTALL)
                for match in matches:
                    if len(match) == 2:
                        if match[0].upper() in self.HTTP_METHODS:
                            method, url = match[0].upper(), match[1]
                        else:
                            url, method = match[0], match[1].upper()
                    else:
                        url = match[0] if isinstance(match, tuple) else match
                        method = "GET"

                    path = urlparse(url).path
                    path = self._clean_path(path)
                    if not path:
                        continue

                    key = f"{method} {path}"
                    if key not in seen:
                        seen.add(key)
                        endpoints.append(ExtractedEndpoint(
                            method=method,
                            path=path,
                            raw_text=text[:300]
                        ))

            # Parse formato fetch/axios
            fetch_pattern = r'(?:fetch|axios)\s*\(\s*[\'"`]([^\'"]+)[\'"`].*?method\s*:\s*[\'"`](GET|POST|PUT|PATCH|DELETE)[\'"`]'
            matches = re.findall(fetch_pattern, text, re.IGNORECASE | re.DOTALL)
            for url, method in matches:
                path = urlparse(url).path if url.startswith('http') else url
                path = self._clean_path(path)
                if not path:
                    continue

                key = f"{method.upper()} {path}"
                if key not in seen:
                    seen.add(key)
                    endpoints.append(ExtractedEndpoint(
                        method=method.upper(),
                        path=path,
                        raw_text=text[:300]
                    ))

        return endpoints

    def _extract_endpoints_from_tables(self, soup, seen: set) -> List[ExtractedEndpoint]:
        """Extrai endpoints de tabelas HTML."""
        endpoints = []
        tables = soup.find_all('table')

        for table in tables:
            headers = [th.get_text(strip=True).lower() for th in table.find_all('th')]

            # Verificar se parece tabela de API
            api_indicators = ['method', 'endpoint', 'path', 'url', 'método', 'rota', 'http']
            if not any(ind in ' '.join(headers) for ind in api_indicators):
                continue

            for row in table.find_all('tr')[1:]:
                cells = [td.get_text(strip=True) for td in row.find_all(['td', 'th'])]
                if len(cells) < 2:
                    continue

                # Tentar identificar colunas de method e path
                method = None
                path = None
                summary = None

                for i, cell in enumerate(cells):
                    cell_upper = cell.upper()
                    if cell_upper in self.HTTP_METHODS:
                        method = cell_upper
                    elif cell.startswith('/') or '/api' in cell:
                        path = cell
                    elif method and path and not summary and len(cell) > 5:
                        summary = cell

                if method and path:
                    path = self._clean_path(path)
                    if not path:
                        continue

                    key = f"{method} {path}"
                    if key not in seen:
                        seen.add(key)
                        endpoints.append(ExtractedEndpoint(
                            method=method,
                            path=path,
                            summary=summary,
                            raw_text=' | '.join(cells)
                        ))

        return endpoints

    def _extract_endpoints_from_semantic_html(self, soup, seen: set) -> List[ExtractedEndpoint]:
        """Extrai endpoints de elementos HTML semânticos comuns em docs de API."""
        endpoints = []

        # Classes/IDs comuns em documentação de API
        api_selectors = [
            '[class*="endpoint"]',
            '[class*="api-method"]',
            '[class*="http-method"]',
            '[class*="operation"]',
            '[data-method]',
            '.method-GET', '.method-POST', '.method-PUT', '.method-DELETE',
        ]

        for selector in api_selectors:
            try:
                elements = soup.select(selector)
                for elem in elements:
                    text = elem.get_text(strip=True)

                    # Tentar extrair method e path
                    for pattern in self.ENDPOINT_PATTERNS[:2]:
                        match = re.search(pattern, text, re.IGNORECASE)
                        if match:
                            method = match.group(1).upper()
                            path = self._clean_path(match.group(2))
                            if not path:
                                continue

                            key = f"{method} {path}"
                            if key not in seen:
                                seen.add(key)
                                endpoints.append(ExtractedEndpoint(
                                    method=method,
                                    path=path,
                                    raw_text=text[:200]
                                ))
                            break
            except Exception:
                continue

        # ESTRATÉGIA ADICIONAL: Detectar formato ReadMe/Asaas (class*="method" + class*="url")
        endpoints.extend(self._extract_endpoints_from_readme_format(soup, seen))

        # ESTRATÉGIA 5: Extrair de navegação lateral (comum em docs de API)
        endpoints.extend(self._extract_endpoints_from_navigation(soup, seen))

        return endpoints

    def _extract_endpoints_from_readme_format(self, soup, seen: set) -> List[ExtractedEndpoint]:
        """Extrai endpoints do formato ReadMe docs (usado por Asaas, etc)."""
        endpoints = []

        try:
            # Buscar elementos com classe contendo "method" que têm apenas GET/POST/etc
            method_elements = soup.select('[class*="method"]')

            for method_elem in method_elements:
                method_text = method_elem.get_text(strip=True).upper()

                # Verificar se é um método HTTP válido
                if method_text not in self.HTTP_METHODS:
                    continue

                # Buscar o path próximo (pode estar em elemento irmão ou pai)
                path = None

                # Estratégia 1: Buscar em elementos irmãos
                for sibling in method_elem.find_next_siblings()[:5]:
                    sibling_text = sibling.get_text(strip=True)
                    if sibling_text.startswith('/') or '/v' in sibling_text:
                        path = self._extract_path_from_text(sibling_text)
                        if path:
                            break

                # Estratégia 2: Buscar no elemento pai
                if not path:
                    parent = method_elem.parent
                    if parent:
                        parent_text = parent.get_text(strip=True)
                        path = self._extract_path_from_text(parent_text)

                # Estratégia 3: Buscar em elementos com classe "url" ou "path" próximos
                if not path:
                    container = method_elem.find_parent(['div', 'section', 'article'])
                    if container:
                        url_elem = container.select_one('[class*="url"], [class*="path"]')
                        if url_elem:
                            url_text = url_elem.get_text(strip=True)
                            # Extrair path da URL completa
                            if url_text.startswith('http'):
                                parsed = urlparse(url_text)
                                path = self._clean_path(parsed.path)
                            else:
                                path = self._extract_path_from_text(url_text)

                if path:
                    key = f"{method_text} {path}"
                    if key not in seen:
                        seen.add(key)
                        endpoints.append(ExtractedEndpoint(
                            method=method_text,
                            path=path,
                            raw_text=f"{method_text} {path}"
                        ))

        except Exception as e:
            logger.warning(f"Erro ao extrair endpoints formato ReadMe: {e}")

        return endpoints

    def _extract_path_from_text(self, text: str) -> Optional[str]:
        """Extrai um path de API de um texto."""
        # Buscar padrões de path
        patterns = [
            r'(/v\d+/[a-zA-Z0-9/_\-\{\}]+)',  # /v1/customers, /v3/payments/{id}
            r'(/api/[a-zA-Z0-9/_\-\{\}]+)',    # /api/users
            r'(/[a-zA-Z]+/[a-zA-Z0-9/_\-\{\}]+)',  # /customers/list
        ]

        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return self._clean_path(match.group(1))

        return None

    def _extract_endpoints_from_navigation(self, soup, seen: set) -> List[ExtractedEndpoint]:
        """
        Extrai endpoints de menus de navegação lateral.

        Comum em plataformas como ReadMe, Notion, Stripe, etc.
        """
        endpoints = []

        try:
            # Seletores comuns para navegação de API docs
            nav_selectors = [
                'nav [class*="sidebar"]',
                '[class*="sidebar"] a',
                '[class*="navigation"] a',
                '[class*="nav-item"] a',
                '[class*="menu"] a[href*="/reference"]',
                '[class*="toc"] a',
                'aside a',
            ]

            for selector in nav_selectors:
                try:
                    links = soup.select(selector)
                    for link in links:
                        href = link.get('href', '')
                        text = link.get_text(strip=True)

                        # Verificar se o texto do link contém método HTTP
                        for method in self.HTTP_METHODS:
                            if method in text.upper():
                                # Extrair path do texto ou href
                                path = self._extract_path_from_text(text)
                                if not path:
                                    path = self._extract_path_from_text(href)

                                if path:
                                    key = f"{method} {path}"
                                    if key not in seen:
                                        seen.add(key)
                                        endpoints.append(ExtractedEndpoint(
                                            method=method,
                                            path=path,
                                            summary=text,
                                            raw_text=f"{text} ({href})"
                                        ))
                                break
                except Exception:
                    continue

            # ESTRATÉGIA ADICIONAL: Detectar títulos de página que são endpoints
            # Ex: "GET /v1/users" ou "Create a user - POST /users"
            title_text = ""
            for title_elem in soup.find_all(['h1', 'h2', 'title']):
                title_text += " " + title_elem.get_text(strip=True)

            for pattern in self.ENDPOINT_PATTERNS:
                matches = re.findall(pattern, title_text, re.IGNORECASE)
                for match in matches:
                    if len(match) == 2:
                        if match[0].upper() in self.HTTP_METHODS:
                            method, path = match[0].upper(), match[1]
                        else:
                            path, method = match[0], match[1].upper()

                        path = self._clean_path(path)
                        if path:
                            key = f"{method} {path}"
                            if key not in seen:
                                seen.add(key)
                                endpoints.append(ExtractedEndpoint(
                                    method=method,
                                    path=path,
                                    summary=title_text[:100],
                                    raw_text=title_text[:200]
                                ))

        except Exception as e:
            logger.warning(f"Erro ao extrair endpoints da navegação: {e}")

        return endpoints

    def _clean_path(self, path: str) -> Optional[str]:
        """Limpa e valida um path de endpoint."""
        if not path:
            return None

        # Remover espaços
        path = path.strip()

        # Garantir que começa com /
        if not path.startswith('/'):
            return None

        # Remover query strings
        path = path.split('?')[0]

        # Remover fragmentos
        path = path.split('#')[0]

        # Validar caracteres
        if not re.match(r'^/[a-zA-Z0-9/_\-\{\}\.\:]+$', path):
            return None

        # Remover trailing slash (exceto se for apenas /)
        if len(path) > 1:
            path = path.rstrip('/')

        # NOVO: Filtrar paths que parecem ser títulos de seções convertidos em paths
        # Exemplo de path falso: /v1/retornarlistagemdeprodutos (título: "Retornar listagem de produtos")
        # Exemplo de path real: /v1/produtos, /v1/produtos/{id}
        if self._looks_like_title_path(path):
            logger.debug(f"🚫 Path rejeitado (parece título): {path}")
            return None

        return path

    def _looks_like_title_path(self, path: str) -> bool:
        """
        Detecta se um path parece ser um título de seção convertido em path.

        Paths falsos típicos:
        - /v1/retornarlistagemdeprodutos (de "Retornar listagem de produtos")
        - /v1/criarproduto (de "Criar produto")
        - /v1/deletarprodutoporid (de "Deletar produto por id")

        Paths reais típicos:
        - /v1/produtos
        - /v1/produtos/{id}
        - /v1/produtos/categorias
        """
        # Dividir em segmentos
        segments = [s for s in path.split('/') if s]

        if not segments:
            return False

        # Pegar o último segmento (mais provável de ser o "nome" do endpoint)
        last_segment = segments[-1]

        # Se contém placeholder {}, é um path real
        if '{' in last_segment:
            return False

        last_segment_lower = last_segment.lower()

        # Filtrar lixo de extração (palavras coladas no final)
        junk_suffixes = ['show', 'hide', 'toggle', 'click', 'button', 'link', 'icon']
        for suffix in junk_suffixes:
            if last_segment_lower.endswith(suffix) and len(last_segment) > len(suffix) + 3:
                # Verificar se é camelCase colado (ex: "unidades-medidaShow")
                if last_segment[-len(suffix):] != last_segment[-len(suffix):].lower():
                    return True

        # Palavras que indicam título de ação (em português) - SEMPRE filtrar
        # Se o segmento COMEÇA com uma palavra de ação, é título falso
        action_prefixes = [
            'retornar', 'listar', 'buscar', 'obter', 'consultar', 'get',
            'criar', 'adicionar', 'inserir', 'cadastrar', 'novo', 'new',
            'atualizar', 'editar', 'modificar', 'alterar', 'update',
            'deletar', 'remover', 'excluir', 'apagar', 'delete',
        ]

        for prefix in action_prefixes:
            if last_segment_lower.startswith(prefix):
                # É um título de ação convertido em path
                logger.debug(f"🚫 Path rejeitado (começa com '{prefix}'): {path}")
                return True

        # Sufixos que indicam título de ação
        action_suffixes = ['porid', 'porfiltro', 'porcodigo', 'pornome', 'byid', 'byname']
        for suffix in action_suffixes:
            if last_segment_lower.endswith(suffix):
                return True

        # Se o segmento é muito longo (>20 chars) e não tem separadores (-,_), provavelmente é título
        if len(last_segment) > 20 and '-' not in last_segment and '_' not in last_segment:
            return True

        return False

    def _find_context(self, text: str, pattern: str, context_chars: int = 400) -> str:
        """Encontra contexto ao redor de um padrão no texto."""
        idx = text.find(pattern)
        if idx == -1:
            return ""

        start = max(0, idx - context_chars // 2)
        end = min(len(text), idx + len(pattern) + context_chars // 2)

        return text[start:end]
