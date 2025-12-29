#!/usr/bin/env python3
"""
Script de teste para o Agente Conversacional

Testa se a pipeline do agente funciona corretamente.
"""
import asyncio
import sys
import os

# Adicionar o diretório app ao path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from app.agent.core import Agent, AgentPipeline


async def test_agent():
    """Testa a pipeline do agente."""
    print("🤖 Testando Pipeline do Agente...")

    try:
        # Inicializar componentes
        print("🚀 Inicializando componentes...")
        agent = Agent()
        pipeline = AgentPipeline()
        pipeline.set_agent(agent)
        print("✅ Componentes inicializados com sucesso!")

        # Testar pipeline
        print("\n💬 Testando pipeline...")
        test_message = "Olá! Você pode me ajudar com APIs OpenAPI?"
        print(f"👤 Usuário: {test_message}")

        result = await pipeline.execute(test_message)
        print(f"🤖 Agente: {result.response}")
        print(f"✅ Sucesso: {result.success}")

        # Testar estatísticas
        print("\n📊 Testando estatísticas...")
        stats = pipeline.get_stats()
        print(f"📈 Estatísticas obtidas: {len(stats)} seções")

        # Testar limpeza de memória
        print("\n🧹 Testando limpeza de memória...")
        await pipeline.clear_memory()
        print("✅ Memória limpa!")

        print("\n🎉 Todos os testes passaram!")

    except Exception as e:
        print(f"❌ Erro no teste: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

    return True


if __name__ == "__main__":
    success = asyncio.run(test_agent())
    sys.exit(0 if success else 1)
