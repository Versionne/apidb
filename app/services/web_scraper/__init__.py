"""
Web Scraper Service

Serviço para scraping de documentação de APIs usando Playwright.
"""
from app.services.web_scraper.playwright_engine import PlaywrightEngine
from app.services.web_scraper.content_extractor import ContentExtractor, ExtractedDocumentation, ExtractedEndpoint
from app.services.web_scraper.documentation_crawler import DocumentationCrawler

__all__ = [
    "PlaywrightEngine",
    "ContentExtractor",
    "ExtractedDocumentation",
    "ExtractedEndpoint",
    "DocumentationCrawler",
]
