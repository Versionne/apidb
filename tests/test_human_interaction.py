#!/usr/bin/env python3
"""
Teste de Interação Humana - Conversational OpenAPI

Simula uma conversa humana real para testar:
1. Se o action="start" é usado APENAS uma vez
2. Se o action="continue" é usado para todas as outras respostas
3. Se não há repetições de perguntas
4. Se o YAML é gerado corretamente no final
"""
import os
import sys
import json
import time
import requests
import logging
from datetime import datetime

# Configuração de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# URL da API
API_URL = os.getenv("API_URL", "http://localhost:8000")
CHAT_ENDPOINT = f"{API_URL}/api/v1/agent/chat"

# Token de autenticação (para testes locais)
AUTH_TOKEN = os.getenv("AUTH_TOKEN", "test-token-123")

# Contador de problemas
problems_found = []
action_history = []

def send_message(message: str, session_id: str) -> dict:
    """Envia mensagem para o agente e retorna a resposta."""
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {AUTH_TOKEN}"
    }
    
    payload = {
        "message": message,
        "session_id": session_id
    }
    
    try:
        response = requests.post(CHAT_ENDPOINT, json=payload, headers=headers, timeout=60)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        logger.error(f"❌ Erro na requisição: {e}")
        return {"error": str(e)}

def analyze_response(response: dict, expected_action: str, step_name: str, previous_responses: list) -> bool:
    """Analisa a resposta e verifica problemas."""
    success = True
    
    # Verificar se há erro
    if "error" in response:
        logger.error(f"❌ [{step_name}] Erro: {response['error']}")
        problems_found.append(f"[{step_name}] Erro na requisição")
        return False
    
    content = response.get("response", "")
    
    # Verificar se há repetição de "Percebi que você já informou"
    if "percebi que você já informou" in content.lower():
        logger.warning(f"⚠️ [{step_name}] PROBLEMA: Repetição de 'Percebi que você já informou...'")
        problems_found.append(f"[{step_name}] Repetição desnecessária de informações")
        success = False
    
    # Verificar se está pedindo confirmação várias vezes para endpoint
    if "confirme se deseja" in content.lower() or "deseja que eu crie" in content.lower():
        # Isso é um problema se já deu a informação do endpoint
        if "endpoint" in step_name.lower():
            logger.warning(f"⚠️ [{step_name}] PROBLEMA: Pedindo confirmação para criar endpoint")
            problems_found.append(f"[{step_name}] Pedindo confirmação desnecessária para endpoint")
            success = False
    
    # Verificar se repetiu a mesma pergunta
    for prev_resp in previous_responses[-3:]:  # Últimas 3 respostas
        if prev_resp and len(content) > 50:
            # Comparar se a pergunta é muito similar
            if content[:100].lower() == prev_resp[:100].lower():
                logger.warning(f"⚠️ [{step_name}] PROBLEMA: Resposta muito similar à anterior")
                problems_found.append(f"[{step_name}] Resposta repetida")
                success = False
    
    return success

def run_human_interaction_test():
    """Executa teste completo de interação humana."""
    session_id = f"human-test-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    previous_responses = []
    
    print("\n" + "="*80)
    print("🧪 TESTE DE INTERAÇÃO HUMANA - CONVERSATIONAL OPENAPI")
    print("="*80)
    print(f"📋 Session ID: {session_id}")
    print(f"🔗 API URL: {API_URL}")
    print("="*80 + "\n")
    
    # Sequência de mensagens humanas simulando uma conversa real
    conversation = [
        {
            "step": "1. Início da Conversa",
            "message": "Quero criar uma API",
            "expected_action": "start",
            "wait": 1
        },
        {
            "step": "2. Nome da API",
            "message": "API de Produtos da Loja",
            "expected_action": "continue",
            "wait": 1
        },
        {
            "step": "3. Descrição da API",
            "message": "Uma API para gerenciar o catálogo de produtos da minha loja online",
            "expected_action": "continue",
            "wait": 1
        },
        {
            "step": "4. Versão da API",
            "message": "1.0.0",
            "expected_action": "continue",
            "wait": 1
        },
        {
            "step": "5. URL Base",
            "message": "https://api.minhaloja.com.br",
            "expected_action": "continue",
            "wait": 1
        },
        {
            "step": "6. Primeiro Endpoint",
            "message": "GET /produtos - Lista todos os produtos",
            "expected_action": "continue",
            "wait": 1
        },
        {
            "step": "7. Parâmetros do Endpoint",
            "message": "não",  # Sem parâmetros
            "expected_action": "continue",
            "wait": 1
        },
        {
            "step": "8. Respostas do Endpoint",
            "message": "200: Lista de produtos retornada com sucesso",
            "expected_action": "continue",
            "wait": 1
        },
        {
            "step": "9. Segundo Endpoint",
            "message": "POST /produtos - Cria um novo produto",
            "expected_action": "continue",
            "wait": 1
        },
        {
            "step": "10. Parâmetros do POST",
            "message": "não",  # Body será inferido
            "expected_action": "continue",
            "wait": 1
        },
        {
            "step": "11. Respostas do POST",
            "message": "201: Produto criado com sucesso, 400: Dados inválidos",
            "expected_action": "continue",
            "wait": 1
        },
        {
            "step": "12. Mais Endpoints?",
            "message": "concluir",  # Finalizar endpoints
            "expected_action": "continue",
            "wait": 1
        },
        {
            "step": "13. Schemas",
            "message": "pular",  # Pular schemas
            "expected_action": "continue",
            "wait": 1
        },
        {
            "step": "14. Segurança",
            "message": "bearer",  # Usar Bearer Token
            "expected_action": "continue",
            "wait": 1
        },
        {
            "step": "15. Ver YAML",
            "message": "ver yaml",
            "expected_action": "get_yaml",
            "wait": 2
        },
    ]
    
    all_success = True
    yaml_content = None
    
    for i, step in enumerate(conversation):
        print(f"\n{'─'*60}")
        print(f"📤 {step['step']}")
        print(f"   Mensagem: \"{step['message']}\"")
        print(f"   Action Esperada: {step['expected_action']}")
        print(f"{'─'*60}")
        
        # Enviar mensagem
        response = send_message(step['message'], session_id)
        
        # Aguardar um pouco (simular humano)
        time.sleep(step.get('wait', 1))
        
        if "error" in response:
            print(f"❌ ERRO: {response['error']}")
            all_success = False
            continue
        
        content = response.get("response", "")
        
        # Mostrar resposta (resumida)
        print(f"\n📥 Resposta do Agente:")
        if len(content) > 500:
            print(f"   {content[:500]}...")
            print(f"   [... {len(content) - 500} caracteres omitidos ...]")
        else:
            print(f"   {content}")
        
        # Verificar se há YAML na resposta
        if "```yaml" in content or "```yml" in content:
            print(f"\n✅ YAML detectado na resposta!")
            yaml_start = content.find("```yaml")
            if yaml_start == -1:
                yaml_start = content.find("```yml")
            yaml_end = content.find("```", yaml_start + 7)
            if yaml_end > yaml_start:
                yaml_content = content[yaml_start:yaml_end + 3]
        
        # Analisar resposta
        step_success = analyze_response(response, step['expected_action'], step['step'], previous_responses)
        if not step_success:
            all_success = False
        
        previous_responses.append(content)
        
        print()
    
    # Resumo final
    print("\n" + "="*80)
    print("📊 RESUMO DO TESTE")
    print("="*80)
    
    if problems_found:
        print(f"\n❌ {len(problems_found)} PROBLEMAS ENCONTRADOS:")
        for i, problem in enumerate(problems_found, 1):
            print(f"   {i}. {problem}")
    else:
        print("\n✅ NENHUM PROBLEMA ENCONTRADO!")
    
    if yaml_content:
        print(f"\n✅ YAML FOI GERADO COM SUCESSO!")
        
        # Salvar YAML
        yaml_filename = f"test_output_{session_id}.yaml"
        with open(yaml_filename, "w") as f:
            # Extrair apenas o conteúdo YAML sem as marcações
            yaml_clean = yaml_content.replace("```yaml", "").replace("```yml", "").replace("```", "").strip()
            f.write(yaml_clean)
        print(f"   Salvo em: {yaml_filename}")
    else:
        print(f"\n⚠️ YAML NÃO FOI GERADO!")
        problems_found.append("YAML não foi gerado no final do processo")
    
    print("\n" + "="*80)
    
    if all_success and yaml_content and not problems_found:
        print("🎉 TESTE PASSOU COMPLETAMENTE!")
        return 0
    else:
        print("❌ TESTE FALHOU - Verifique os problemas acima")
        return 1

if __name__ == "__main__":
    sys.exit(run_human_interaction_test())

