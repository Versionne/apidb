"""
Playwright Engine for Web Scraping

Gerencia o ciclo de vida do browser e renderização de páginas.
"""
import logging
import re
from typing import Any, Dict, List, Optional
from contextlib import asynccontextmanager
from urllib.parse import urljoin

logger = logging.getLogger(__name__)


class PlaywrightEngine:
    """
    Wrapper async do Playwright para scraping de documentação.

    Features:
    - Inicialização lazy do browser
    - Context management para cleanup adequado
    - Renderização JavaScript com espera configurável
    - Extração de links para crawling
    """

    def __init__(
        self,
        headless: bool = True,
        timeout: int = 30000,
        wait_for_network_idle: bool = True
    ):
        """
        Inicializa o engine.

        Args:
            headless: Executar browser sem interface gráfica
            timeout: Timeout em ms para operações (default: 30s)
            wait_for_network_idle: Aguardar rede ficar idle após load
        """
        self.headless = headless
        self.timeout = timeout
        self.wait_for_network_idle = wait_for_network_idle
        self._browser = None
        self._playwright = None

    async def _ensure_browser(self) -> None:
        """Inicializa browser de forma lazy."""
        if self._browser is None:
            from playwright.async_api import async_playwright

            self._playwright = await async_playwright().start()
            self._browser = await self._playwright.chromium.launch(
                headless=self.headless
            )
            logger.info("🌐 Browser Playwright inicializado")

    async def close(self) -> None:
        """Limpa recursos do browser."""
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None
        logger.info("🌐 Browser Playwright fechado")

    @asynccontextmanager
    async def new_page(self):
        """Cria um novo contexto de página."""
        await self._ensure_browser()
        context = await self._browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        try:
            yield page
        finally:
            await context.close()

    async def fetch_rendered_html(
        self,
        url: str,
        wait_selector: Optional[str] = None,
        wait_time: int = 3000
    ) -> Dict[str, Any]:
        """
        Busca página com renderização JavaScript.

        Args:
            url: URL para buscar
            wait_selector: Seletor CSS para aguardar (opcional)
            wait_time: Tempo adicional de espera em ms após load

        Returns:
            Dict com html, title, url e metadata
        """
        logger.info(f"🔍 Renderizando página: {url}")

        async with self.new_page() as page:
            try:
                # Navegar para URL
                response = await page.goto(url, timeout=self.timeout, wait_until="domcontentloaded")

                # Verificar status HTTP
                if response and response.status >= 400:
                    logger.warning(f"⚠️ HTTP {response.status} para {url}")
                    return {
                        "html": "",
                        "title": "",
                        "url": url,
                        "original_url": url,
                        "success": False,
                        "error": f"HTTP {response.status}"
                    }

                # Aguardar network idle se configurado
                if self.wait_for_network_idle:
                    try:
                        await page.wait_for_load_state("networkidle", timeout=self.timeout)
                    except Exception:
                        # Timeout no network idle não é crítico
                        logger.debug("Network idle timeout - continuando")

                # Aguardar seletor específico se fornecido
                if wait_selector:
                    try:
                        await page.wait_for_selector(wait_selector, timeout=self.timeout)
                    except Exception:
                        logger.debug(f"Seletor {wait_selector} não encontrado")

                # Espera adicional para conteúdo dinâmico
                await page.wait_for_timeout(wait_time)

                # Extrair conteúdo
                html = await page.content()
                title = await page.title()
                final_url = page.url

                logger.info(f"✅ Página renderizada: {len(html)} bytes")

                return {
                    "html": html,
                    "title": title,
                    "url": final_url,
                    "original_url": url,
                    "success": True
                }

            except Exception as e:
                logger.error(f"❌ Falha ao renderizar {url}: {e}")
                return {
                    "html": "",
                    "title": "",
                    "url": url,
                    "original_url": url,
                    "success": False,
                    "error": str(e)
                }

    async def extract_links(
        self,
        url: str,
        link_pattern: Optional[str] = None
    ) -> List[str]:
        """
        Extrai todos os links de uma página, opcionalmente filtrados por padrão.

        Args:
            url: URL para extrair links
            link_pattern: Padrão regex para filtrar links

        Returns:
            Lista de URLs únicos
        """
        result = await self.fetch_rendered_html(url)
        if not result["success"]:
            return []

        async with self.new_page() as page:
            await page.set_content(result["html"])

            # Obter todos os hrefs
            links = await page.evaluate('''
                () => Array.from(document.querySelectorAll('a[href]'))
                    .map(a => a.href)
                    .filter(href => href && !href.startsWith('javascript:') && !href.startsWith('#'))
            ''')

            # Converter para URLs absolutos
            base_url = result["url"]
            absolute_links = []
            for link in links:
                if link.startswith('http'):
                    absolute_links.append(link)
                elif link.startswith('/'):
                    absolute_links.append(urljoin(base_url, link))

            # Filtrar por padrão se fornecido
            if link_pattern:
                pattern = re.compile(link_pattern, re.IGNORECASE)
                absolute_links = [l for l in absolute_links if pattern.search(l)]

            # Remover duplicados mantendo ordem
            seen = set()
            unique_links = []
            for link in absolute_links:
                if link not in seen:
                    seen.add(link)
                    unique_links.append(link)

            logger.info(f"🔗 {len(unique_links)} links extraídos de {url}")
            return unique_links

    async def take_screenshot(self, url: str, output_path: str) -> bool:
        """
        Captura screenshot de uma página (útil para debug).

        Args:
            url: URL para capturar
            output_path: Caminho do arquivo de saída

        Returns:
            True se sucesso
        """
        async with self.new_page() as page:
            try:
                await page.goto(url, timeout=self.timeout)
                await page.wait_for_load_state("networkidle", timeout=self.timeout)
                await page.screenshot(path=output_path, full_page=True)
                logger.info(f"📸 Screenshot salvo: {output_path}")
                return True
            except Exception as e:
                logger.error(f"❌ Falha ao capturar screenshot: {e}")
                return False
