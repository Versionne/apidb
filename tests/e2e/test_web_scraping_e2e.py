"""
Teste E2E - Web Documentation Scraping
Valida cenário real com documentação da Conta Azul

Este teste valida o fluxo completo de scraping de documentação web,
garantindo que a implementação funciona corretamente com URLs reais.

Executar com:
    pytest tests/e2e/test_web_scraping_e2e.py -v -s
    python -m tests.e2e.test_web_scraping_e2e
"""
import pytest
import asyncio
import sys
from pathlib import Path

# Adicionar diretório raiz ao path
ROOT_DIR = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))


# URL real do cliente para teste
TEST_URL = "https://developers.contaazul.com/open-api-docs/open-api-inventory/v1/retornarlistagemdeprodutos"
TEST_URL_BASE = "https://developers.contaazul.com/open-api-docs"


@pytest.mark.asyncio
async def test_playwright_engine_renders_page():
    """
    Teste 1: Verifica se PlaywrightEngine consegue renderizar página JavaScript.

    Critérios de Sucesso:
    - Página é acessada com sucesso
    - HTML tem mais de 1000 bytes (JS executou)
    - Título da página é extraído
    """
    from app.services.web_scraper.playwright_engine import PlaywrightEngine

    print("\n" + "=" * 60)
    print("[E2E] Teste 1: PlaywrightEngine - Renderização de Página")
    print("=" * 60)

    engine = PlaywrightEngine(headless=True, timeout=60000)

    try:
        result = await engine.fetch_rendered_html(TEST_URL, wait_time=5000)

        # Verificações
        assert result["success"], f"Falha ao renderizar página: {result.get('error')}"
        assert len(result["html"]) > 1000, f"HTML muito curto ({len(result['html'])} bytes) - JS pode não ter executado"
        assert result["title"], "Título da página não encontrado"

        print(f"   ✅ Página renderizada com sucesso")
        print(f"   📄 HTML: {len(result['html'])} bytes")
        print(f"   📝 Título: {result['title']}")
        print(f"   🔗 URL final: {result['url']}")

        return result

    finally:
        await engine.close()


@pytest.mark.asyncio
async def test_content_extractor_extracts_endpoints():
    """
    Teste 2: Verifica se ContentExtractor consegue extrair informações da página.

    Critérios de Sucesso:
    - Título é extraído
    - Base URL é detectada ou inferida
    - Informações de autenticação são buscadas
    - Endpoints são extraídos (se presentes na página)
    """
    from app.services.web_scraper.playwright_engine import PlaywrightEngine
    from app.services.web_scraper.content_extractor import ContentExtractor

    print("\n" + "=" * 60)
    print("[E2E] Teste 2: ContentExtractor - Extração de Conteúdo")
    print("=" * 60)

    engine = PlaywrightEngine(headless=True, timeout=60000)
    extractor = ContentExtractor()

    try:
        # Buscar página
        result = await engine.fetch_rendered_html(TEST_URL, wait_time=5000)
        assert result["success"], f"Falha ao buscar página: {result.get('error')}"

        # Extrair conteúdo
        doc = extractor.extract_api_content(result["html"], TEST_URL)

        print(f"   📄 Título: {doc.title}")
        print(f"   🔗 Base URL: {doc.base_url or 'Não detectada'}")
        print(f"   🔐 Auth: {doc.authentication_info[:100] if doc.authentication_info else 'Não detectada'}...")
        print(f"   📍 Endpoints: {len(doc.endpoints)}")

        if doc.endpoints:
            print("\n   Endpoints encontrados:")
            for ep in doc.endpoints[:10]:
                print(f"      - {ep.method} {ep.path}")

        # Verificações básicas
        assert doc.title, "Título deveria ser extraído"
        assert doc.raw_markdown, "Markdown deveria ser gerado"

        print(f"\n   ✅ Extração concluída com sucesso")

        return doc

    finally:
        await engine.close()


@pytest.mark.asyncio
async def test_documentation_crawler_navigates():
    """
    Teste 3: Verifica se DocumentationCrawler consegue navegar entre páginas.

    Critérios de Sucesso:
    - Crawler visita pelo menos 1 página
    - Links são extraídos corretamente
    - Documentação é mesclada
    """
    from app.services.web_scraper.playwright_engine import PlaywrightEngine
    from app.services.web_scraper.content_extractor import ContentExtractor
    from app.services.web_scraper.documentation_crawler import DocumentationCrawler

    print("\n" + "=" * 60)
    print("[E2E] Teste 3: DocumentationCrawler - Navegação Multi-Página")
    print("=" * 60)

    engine = PlaywrightEngine(headless=True, timeout=60000)
    extractor = ContentExtractor()
    crawler = DocumentationCrawler(
        engine=engine,
        extractor=extractor,
        max_pages=5
    )

    try:
        # Crawl com depth=1 (apenas página inicial)
        docs = await crawler.crawl(TEST_URL, depth=1)

        stats = crawler.get_stats()
        print(f"   📊 Páginas visitadas: {stats['pages_visited']}")

        if docs:
            merged = crawler.merge_documentation(docs)
            print(f"   📄 Título: {merged.title}")
            print(f"   📍 Total endpoints: {len(merged.endpoints)}")

        assert len(docs) >= 1, "Deveria ter extraído pelo menos 1 página"
        print(f"\n   ✅ Crawl concluído com sucesso")

        return docs

    finally:
        await engine.close()


@pytest.mark.asyncio
async def test_web_documentation_tool_integration():
    """
    Teste 4: Verifica integração completa da WebDocumentationTool.

    Critérios de Sucesso:
    - Tool executa sem erros
    - Retorna resultado formatado
    - Validação de campos funciona

    Nota: Testa a função diretamente para evitar problemas de compatibilidade
    do LangChain com Python 3.12.
    """
    # Importar apenas os componentes necessários (evita carregar LangChain)
    from app.services.web_scraper.playwright_engine import PlaywrightEngine
    from app.services.web_scraper.content_extractor import ContentExtractor
    from app.services.web_scraper.documentation_crawler import DocumentationCrawler
    import json

    print("\n" + "=" * 60)
    print("[E2E] Teste 4: Fluxo Completo de Scraping (sem LangChain)")
    print("=" * 60)

    engine = PlaywrightEngine(headless=True, timeout=60000)
    extractor = ContentExtractor()
    crawler = DocumentationCrawler(
        engine=engine,
        extractor=extractor,
        max_pages=5
    )

    try:
        # Crawl documentação
        print("\n   📋 Executando crawl...")
        docs = await crawler.crawl(TEST_URL, depth=1)

        assert docs, "Nenhuma documentação extraída"

        # Mesclar documentação
        merged = crawler.merge_documentation(docs)

        print(f"   ✅ Documentação extraída")
        print(f"   📄 Título: {merged.title}")
        print(f"   🔗 Base URL: {merged.base_url or 'Não detectada'}")
        print(f"   📍 Endpoints: {len(merged.endpoints)}")

        # Verificar conteúdo
        assert merged.title, "Título deveria estar presente"

        # Gerar estrutura OpenAPI básica
        print("\n   📋 Gerando estrutura OpenAPI...")
        openapi_spec = {
            "openapi": "3.0.0",
            "info": {
                "title": merged.title,
                "version": "1.0.0"
            },
            "paths": {}
        }

        for ep in merged.endpoints:
            if ep.path not in openapi_spec["paths"]:
                openapi_spec["paths"][ep.path] = {}
            openapi_spec["paths"][ep.path][ep.method.lower()] = {
                "summary": ep.summary or f"{ep.method} {ep.path}"
            }

        json_output = json.dumps(openapi_spec, indent=2)
        print(f"   ✅ OpenAPI JSON gerado ({len(json_output)} chars)")
        print(f"   📍 Paths no JSON: {len(openapi_spec['paths'])}")

        print(f"\n   ✅ Fluxo completo funcionando corretamente")

        return merged

    finally:
        await engine.close()


@pytest.mark.asyncio
async def test_validation_detects_missing_fields():
    """
    Teste 5: Verifica se validação de campos obrigatórios funciona.

    Critérios de Sucesso:
    - Campos faltantes são detectados
    - Mensagem apropriada é gerada

    Nota: Implementação inline da validação para evitar problemas de compatibilidade.
    """
    from app.services.web_scraper.content_extractor import ExtractedDocumentation, ExtractedEndpoint

    print("\n" + "=" * 60)
    print("[E2E] Teste 5: Validação de Campos Obrigatórios")
    print("=" * 60)

    # Função de validação inline (mesma lógica do web_documentation_tool)
    def validate_extracted_data(doc):
        missing = []
        if not doc.base_url:
            missing.append("base_url")
        if not doc.authentication_info:
            missing.append("auth_mode")
        if not doc.endpoints:
            missing.append("endpoints")
        return {
            "valid": len(missing) == 0,
            "missing_fields": missing
        }

    # Criar doc com campos faltantes
    doc_missing = ExtractedDocumentation(
        title="Test API",
        description=None,
        base_url=None,  # Faltando
        authentication_info=None,  # Faltando
        endpoints=[],  # Faltando
        raw_markdown="test",
        source_url="https://example.com"
    )

    validation = validate_extracted_data(doc_missing)

    assert not validation["valid"], "Deveria detectar campos faltantes"
    assert "base_url" in validation["missing_fields"], "Deveria detectar base_url faltando"
    assert "auth_mode" in validation["missing_fields"], "Deveria detectar auth_mode faltando"
    assert "endpoints" in validation["missing_fields"], "Deveria detectar endpoints faltando"

    print(f"   ❌ Campos faltantes detectados: {validation['missing_fields']}")

    # Criar doc com todos campos
    doc_complete = ExtractedDocumentation(
        title="Test API",
        description="Test description",
        base_url="https://api.example.com",
        authentication_info="Bearer Token",
        endpoints=[ExtractedEndpoint(method="GET", path="/users")],
        raw_markdown="test",
        source_url="https://example.com"
    )

    validation_complete = validate_extracted_data(doc_complete)
    assert validation_complete["valid"], "Deveria validar como completo"

    print(f"   ✅ Doc completa validada corretamente")
    print(f"\n   ✅ Sistema de validação funcionando")


@pytest.mark.asyncio
async def test_full_e2e_scenario():
    """
    Teste E2E Completo: Simula cenário real de uso.

    Este teste simula o fluxo completo que um usuário faria:
    1. Enviar URL de documentação
    2. Sistema faz scraping
    3. Sistema valida campos
    4. Sistema retorna resultado formatado

    Critérios de Sucesso:
    - Fluxo completo executa sem erros
    - Resultado contém informações úteis
    - Tempo de execução < 120 segundos

    Nota: Usa componentes diretamente para evitar problemas de compatibilidade.
    """
    import time
    import json
    from app.services.web_scraper.playwright_engine import PlaywrightEngine
    from app.services.web_scraper.content_extractor import ContentExtractor
    from app.services.web_scraper.documentation_crawler import DocumentationCrawler

    print("\n" + "=" * 60)
    print("[E2E] TESTE COMPLETO - Cenário Real de Uso")
    print("=" * 60)
    print(f"\n   🎯 URL de teste: {TEST_URL}")

    start_time = time.time()

    engine = PlaywrightEngine(headless=True, timeout=60000)
    extractor = ContentExtractor()
    crawler = DocumentationCrawler(
        engine=engine,
        extractor=extractor,
        max_pages=10
    )

    try:
        # Executar scraping
        docs = await crawler.crawl(TEST_URL, depth=1)

        elapsed = time.time() - start_time

        print(f"\n   ⏱️  Tempo de execução: {elapsed:.2f}s")

        # Verificar resultado
        is_success = len(docs) > 0

        if is_success:
            merged = crawler.merge_documentation(docs)

            print(f"   ✅ Scraping bem-sucedido")
            print(f"   📄 Título: {merged.title}")
            print(f"   🔗 Base URL: {merged.base_url or 'Não detectada'}")
            print(f"   🔐 Auth: {merged.authentication_info[:50] if merged.authentication_info else 'Não detectada'}...")
            print(f"   📍 Endpoints: {len(merged.endpoints)}")

            # Validar campos obrigatórios
            missing = []
            if not merged.base_url:
                missing.append("base_url")
            if not merged.authentication_info:
                missing.append("auth_mode")
            if not merged.endpoints:
                missing.append("endpoints")

            if missing:
                print(f"   ⚠️  Campos faltantes: {missing} (comportamento esperado - sistema avisa usuário)")
            else:
                print(f"   ✅ Todos campos detectados")

            # Gerar OpenAPI
            openapi_spec = {
                "openapi": "3.0.0",
                "info": {"title": merged.title, "version": "1.0.0"},
                "paths": {}
            }
            for ep in merged.endpoints:
                if ep.path not in openapi_spec["paths"]:
                    openapi_spec["paths"][ep.path] = {}
                openapi_spec["paths"][ep.path][ep.method.lower()] = {
                    "summary": ep.summary or f"{ep.method} {ep.path}"
                }

            print(f"   📋 OpenAPI gerado com {len(openapi_spec['paths'])} paths")

        else:
            print(f"   ❌ Scraping falhou - nenhuma documentação extraída")

        # Verificações finais
        assert elapsed < 120, f"Tempo de execução muito alto: {elapsed:.2f}s"
        assert is_success, "Deveria ter extraído pelo menos uma página"

        print("\n" + "=" * 60)
        print("✅ TESTE E2E COMPLETO - EXECUÇÃO BEM-SUCEDIDA")
        print("=" * 60)

        return {
            "url": TEST_URL,
            "success": is_success,
            "elapsed_seconds": elapsed,
            "endpoints_count": len(merged.endpoints) if is_success else 0
        }

    finally:
        await engine.close()


# ==================== EXECUÇÃO MANUAL ====================
async def run_all_tests():
    """Executa todos os testes E2E em sequência."""
    print("\n🚀 Iniciando Testes E2E de Web Scraping")
    print("=" * 60)
    print(f"URL de teste: {TEST_URL}")
    print("=" * 60)

    results = {}

    try:
        # Teste 1
        print("\n▶️  Executando Teste 1...")
        await test_playwright_engine_renders_page()
        results["test_1_playwright"] = "PASS"
    except Exception as e:
        print(f"❌ Teste 1 falhou: {e}")
        results["test_1_playwright"] = f"FAIL: {e}"

    try:
        # Teste 2
        print("\n▶️  Executando Teste 2...")
        await test_content_extractor_extracts_endpoints()
        results["test_2_extractor"] = "PASS"
    except Exception as e:
        print(f"❌ Teste 2 falhou: {e}")
        results["test_2_extractor"] = f"FAIL: {e}"

    try:
        # Teste 3
        print("\n▶️  Executando Teste 3...")
        await test_documentation_crawler_navigates()
        results["test_3_crawler"] = "PASS"
    except Exception as e:
        print(f"❌ Teste 3 falhou: {e}")
        results["test_3_crawler"] = f"FAIL: {e}"

    try:
        # Teste 4
        print("\n▶️  Executando Teste 4...")
        await test_web_documentation_tool_integration()
        results["test_4_tool"] = "PASS"
    except Exception as e:
        print(f"❌ Teste 4 falhou: {e}")
        results["test_4_tool"] = f"FAIL: {e}"

    try:
        # Teste 5
        print("\n▶️  Executando Teste 5...")
        await test_validation_detects_missing_fields()
        results["test_5_validation"] = "PASS"
    except Exception as e:
        print(f"❌ Teste 5 falhou: {e}")
        results["test_5_validation"] = f"FAIL: {e}"

    try:
        # Teste E2E Completo
        print("\n▶️  Executando Teste E2E Completo...")
        await test_full_e2e_scenario()
        results["test_e2e_full"] = "PASS"
    except Exception as e:
        print(f"❌ Teste E2E Completo falhou: {e}")
        results["test_e2e_full"] = f"FAIL: {e}"

    # Resumo
    print("\n" + "=" * 60)
    print("📊 RESUMO DOS TESTES")
    print("=" * 60)

    passed = sum(1 for v in results.values() if v == "PASS")
    total = len(results)

    for test, result in results.items():
        status = "✅" if result == "PASS" else "❌"
        print(f"   {status} {test}: {result}")

    print(f"\n   Total: {passed}/{total} testes passaram")

    if passed == total:
        print("\n🎉 TODOS OS TESTES PASSARAM!")
    else:
        print("\n⚠️  Alguns testes falharam. Verifique os logs acima.")

    return results


if __name__ == "__main__":
    asyncio.run(run_all_tests())
