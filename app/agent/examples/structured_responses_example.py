"""
Exemplo de Uso das Respostas Estruturadas com JSON OpenAPI

Este exemplo demonstra como usar a nova API com respostas estruturadas
que incluem o JSON OpenAPI em campo separado.
"""

import requests
import json
import time

# Configuração da API
API_BASE_URL = "http://localhost:8000"
API_ENDPOINT = f"{API_BASE_URL}/api/v1/agent/chat"

def chat_with_agent(message: str, session_id: str = None, user_id: str = None) -> dict:
    """
    Envia uma mensagem para o agente e retorna a resposta estruturada.

    Args:
        message: Mensagem do usuário
        session_id: ID da sessão (opcional)
        user_id: ID do usuário (opcional)

    Returns:
        Resposta estruturada da API
    """
    payload = {
        "message": message,
        "session_id": session_id,
        "user_id": user_id
    }

    response = requests.post(API_ENDPOINT, json=payload)
    response.raise_for_status()

    return response.json()

def print_structured_response(response: dict):
    """
    Imprime uma resposta estruturada de forma organizada.

    Args:
        response: Resposta estruturada da API
    """
    print("=" * 60)
    print("📨 RESPOSTA DO AGENTE")
    print("=" * 60)

    # Resposta principal
    print("💬 Resposta:")
    print(response["response"])
    print()

    # JSON OpenAPI (se disponível)
    if response.get("open_api"):
        print("📄 JSON OpenAPI Atual:")
        print(json.dumps(response["open_api"], indent=2, ensure_ascii=False))
        print()

        # Estatísticas rápidas
        openapi = response["open_api"]
        info = openapi.get("info", {})
        paths = openapi.get("paths", {})
        components = openapi.get("components", {})

        print("📊 Estatísticas Rápidas:")
        print(f"  • Título: {info.get('title', 'N/A')}")
        print(f"  • Versão: {info.get('version', 'N/A')}")
        print(f"  • Endpoints: {len(paths)}")
        print(f"  • Schemas: {len(components.get('schemas', {}))}")
        print()

    # Metadados
    metadata = response.get("metadata", {})
    if metadata:
        session_stats = metadata.get("session_stats", {})
        print("📈 Metadados da Sessão:")
        print(f"  • Mensagens na conversa: {session_stats.get('message_count', 0)}")
        print(f"  • Sessão criada em: {session_stats.get('created_at', 'N/A')}")
        print()

    # Sessão
    print(f"🆔 Sessão: {response['session_id']}")
    print(f"✅ Sucesso: {response['success']}")

    if response.get("error"):
        print(f"❌ Erro: {response['error']}")

    print("=" * 60)

def example_conversational_openapi():
    """
    Exemplo completo de criação de API OpenAPI através de conversa.
    """
    print("🚀 Exemplo: Criação de API OpenAPI através de Conversa")
    print("=" * 60)

    session_id = None

    # Passo 1: Iniciar conversa
    print("\n1️⃣ Iniciando conversa...")
    response1 = chat_with_agent("Quero criar uma API para gerenciar produtos")

    session_id = response1["session_id"]  # Pegar session_id gerado
    print_structured_response(response1)

    # Aguardar para simular interação do usuário
    input("🔄 Pressione Enter para continuar para o próximo passo...")

    # Passo 2: Definir título
    print("\n2️⃣ Definindo título da API...")
    response2 = chat_with_agent("API de Produtos", session_id=session_id)
    print_structured_response(response2)

    input("🔄 Pressione Enter para continuar...")

    # Passo 3: Definir descrição
    print("\n3️⃣ Definindo descrição...")
    response3 = chat_with_agent("Gerencia catálogo de produtos de e-commerce", session_id=session_id)
    print_structured_response(response3)

    input("🔄 Pressione Enter para continuar...")

    # Passo 4: Definir versão
    print("\n4️⃣ Definindo versão...")
    response4 = chat_with_agent("1.0.0", session_id=session_id)
    print_structured_response(response4)

    input("🔄 Pressione Enter para continuar...")

    # Passo 5: Definir URL base
    print("\n5️⃣ Definindo URL base...")
    response5 = chat_with_agent("https://api.loja.com", session_id=session_id)
    print_structured_response(response5)

    input("🔄 Pressione Enter para continuar...")

    # Passo 6: Adicionar primeiro endpoint
    print("\n6️⃣ Adicionando primeiro endpoint...")
    response6 = chat_with_agent("GET /produtos", session_id=session_id)
    print_structured_response(response6)

    input("🔄 Pressione Enter para continuar...")

    # Passo 7: Definir resumo do endpoint
    print("\n7️⃣ Definindo resumo do endpoint...")
    response7 = chat_with_agent("Lista todos os produtos disponíveis", session_id=session_id)
    print_structured_response(response7)

    input("🔄 Pressione Enter para continuar...")

    # Passo 8: Definir parâmetros (nenhum)
    print("\n8️⃣ Definindo parâmetros...")
    response8 = chat_with_agent("não", session_id=session_id)
    print_structured_response(response8)

    input("🔄 Pressione Enter para continuar...")

    # Passo 9: Definir respostas
    print("\n9️⃣ Definindo códigos de resposta...")
    response9 = chat_with_agent("200:Operação bem-sucedida, 404:Produtos não encontrados", session_id=session_id)
    print_structured_response(response9)

    input("🔄 Pressione Enter para continuar...")

    # Passo 10: Finalizar endpoints
    print("\n🔟 Finalizando definição de endpoints...")
    response10 = chat_with_agent("concluir", session_id=session_id)
    print_structured_response(response10)

    input("🔄 Pressione Enter para continuar...")

    # Passo 11: Pular schemas por enquanto
    print("\n1️⃣1️⃣ Pulando definição de schemas...")
    response11 = chat_with_agent("pular", session_id=session_id)
    print_structured_response(response11)

    input("🔄 Pressione Enter para continuar...")

    # Passo 12: Configurar segurança (API Key)
    print("\n1️⃣2️⃣ Configurando segurança...")
    response12 = chat_with_agent("1", session_id=session_id)  # Escolhe API Key
    print_structured_response(response12)

    # Mostrar resultado final
    print("\n🎉 API CRIADA COM SUCESSO!")
    print("O JSON OpenAPI completo está disponível no campo 'open_api' da última resposta.")

    # Exemplo de como acessar o JSON final
    final_openapi = response12.get("open_api", {})
    print(f"\n📋 API Final: {final_openapi.get('info', {}).get('title', 'N/A')}")
    print(f"📊 Endpoints: {len(final_openapi.get('paths', {}))}")
    print(f"🔐 Segurança: {len(final_openapi.get('components', {}).get('securitySchemes', {}))}")

def example_accessing_openapi_json():
    """
    Exemplo de como acessar e usar o JSON OpenAPI das respostas.
    """
    print("\n🔧 Exemplo: Acessando JSON OpenAPI das Respostas")
    print("=" * 60)

    # Simular uma resposta da API
    mock_response = {
        "response": "Endpoint adicionado com sucesso!",
        "open_api": {
            "openapi": "3.0.0",
            "info": {
                "title": "API de Produtos",
                "version": "1.0.0",
                "description": "Gerencia catálogo de produtos"
            },
            "servers": [{"url": "https://api.loja.com"}],
            "paths": {
                "/produtos": {
                    "get": {
                        "summary": "Lista produtos",
                        "responses": {
                            "200": {"description": "Sucesso"},
                            "404": {"description": "Não encontrado"}
                        }
                    }
                }
            },
            "components": {
                "securitySchemes": {
                    "ApiKeyAuth": {
                        "type": "apiKey",
                        "in": "header",
                        "name": "X-API-Key"
                    }
                }
            },
            "security": [{"ApiKeyAuth": []}]
        },
        "success": True,
        "session_id": "abc123"
    }

    print("📄 Acessando JSON OpenAPI da resposta:")
    openapi_spec = mock_response["open_api"]

    print(f"Título: {openapi_spec['info']['title']}")
    print(f"Versão: {openapi_spec['info']['version']}")
    print(f"URL Base: {openapi_spec['servers'][0]['url']}")

    print(f"\nEndpoints definidos:")
    for path, methods in openapi_spec["paths"].items():
        for method, details in methods.items():
            print(f"  • {method.upper()} {path}: {details['summary']}")

    print(f"\nEsquemas de segurança:")
    for name, scheme in openapi_spec["components"]["securitySchemes"].items():
        print(f"  • {name}: {scheme['type']} ({scheme['in']})")

    # Salvar em arquivo
    filename = "api_gerada.json"
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(openapi_spec, f, indent=2, ensure_ascii=False)

    print(f"\n💾 JSON salvo em: {filename}")

if __name__ == "__main__":
    print("📋 Exemplos de Respostas Estruturadas com JSON OpenAPI")
    print("=" * 60)

    # Verificar se a API está rodando
    try:
        response = requests.get(f"{API_BASE_URL}/health")
        if response.status_code == 200:
            print("✅ API está rodando! Executando exemplo interativo...")
            example_conversational_openapi()
        else:
            print("❌ API não está respondendo. Mostrando exemplo estático...")
            example_accessing_openapi_json()
    except:
        print("❌ Não foi possível conectar à API. Mostrando exemplo estático...")
        example_accessing_openapi_json()

    print("\n🎯 Resumo dos Benefícios:")
    print("✅ JSON OpenAPI sempre separado em campo dedicado")
    print("✅ Estrutura consistente e previsível")
    print("✅ Fácil processamento por aplicações cliente")
    print("✅ Transparência total na construção")
    print("✅ Compatibilidade com ferramentas existentes")
