#!/usr/bin/env python3
"""
🤖 Chat Interativo - Agente Conversacional Verssione AI

Script para testar o chat conversacional em tempo real.
"""
import requests
import json
import uuid
import sys
from datetime import datetime
from typing import Optional

# Configurações
BASE_URL = "http://localhost:8000"
SESSION_ID = f"interactive-{uuid.uuid4().hex[:8]}"

# Cores para terminal
class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'


def print_header():
    """Imprime cabeçalho do chat."""
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*70}")
    print("🤖 CHAT CONVERSACIONAL - VERSSIONE AI")
    print(f"{'='*70}{Colors.ENDC}\n")
    print(f"{Colors.OKCYAN}📝 Session ID: {Colors.BOLD}{SESSION_ID}{Colors.ENDC}")
    print(f"{Colors.OKCYAN}🔗 API URL: {BASE_URL}{Colors.ENDC}")
    print(f"\n{Colors.WARNING}Comandos especiais:{Colors.ENDC}")
    print(f"  {Colors.OKGREEN}/stats{Colors.ENDC}    - Ver estatísticas")
    print(f"  {Colors.OKGREEN}/clear{Colors.ENDC}    - Limpar memória da sessão")
    print(f"  {Colors.OKGREEN}/health{Colors.ENDC}   - Verificar saúde da API")
    print(f"  {Colors.OKGREEN}/tools{Colors.ENDC}    - Listar ferramentas disponíveis")
    print(f"  {Colors.OKGREEN}/sair{Colors.ENDC}     - Encerrar chat")
    print(f"\n{Colors.HEADER}{'='*70}{Colors.ENDC}\n")


def check_api_health() -> bool:
    """Verifica se a API está rodando."""
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"{Colors.OKGREEN}✅ API está funcionando!{Colors.ENDC}")
            print(f"   Versão: {data.get('version', 'N/A')}")
            print(f"   LLM Provider: {data.get('llm_provider', 'N/A')}\n")
            return True
        else:
            print(f"{Colors.FAIL}❌ API retornou status {response.status_code}{Colors.ENDC}\n")
            return False
    except requests.exceptions.ConnectionError:
        print(f"{Colors.FAIL}❌ Não foi possível conectar à API em {BASE_URL}{Colors.ENDC}")
        print(f"{Colors.WARNING}💡 Certifique-se de que a API está rodando:{Colors.ENDC}")
        print(f"   docker-compose up -d")
        print(f"   ou")
        print(f"   make run\n")
        return False
    except Exception as e:
        print(f"{Colors.FAIL}❌ Erro ao verificar API: {str(e)}{Colors.ENDC}\n")
        return False


def send_message(message: str, session_id: Optional[str] = None) -> dict:
    """Envia mensagem para o agente."""
    try:
        payload = {
            "message": message,
            "session_id": session_id or SESSION_ID
        }
        
        response = requests.post(
            f"{BASE_URL}/api/v1/agent/chat",
            json=payload,
            timeout=300  # 5 minutos para processamento IA
        )
        
        response.raise_for_status()
        return response.json()
    
    except requests.exceptions.Timeout:
        return {
            "success": False,
            "error": "Timeout: A requisição demorou mais de 5 minutos"
        }
    except requests.exceptions.RequestException as e:
        return {
            "success": False,
            "error": f"Erro na requisição: {str(e)}"
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Erro inesperado: {str(e)}"
        }


def get_stats():
    """Obtém estatísticas do agente."""
    try:
        response = requests.get(f"{BASE_URL}/api/v1/agent/stats", timeout=10)
        response.raise_for_status()
        data = response.json()
        
        print(f"\n{Colors.HEADER}📊 ESTATÍSTICAS DO AGENTE{Colors.ENDC}\n")
        
        stats = data.get('stats', {})
        
        # Conversação
        conv_stats = stats.get('conversation', {})
        print(f"{Colors.OKBLUE}💬 Conversação:{Colors.ENDC}")
        print(f"   Mensagens: {conv_stats.get('message_count', 0)}")
        
        # MCP
        mcp_stats = stats.get('mcp', {})
        print(f"\n{Colors.OKBLUE}🔧 MCP:{Colors.ENDC}")
        print(f"   Execuções: {mcp_stats.get('execution_count', 0)}")
        print(f"   Última execução: {mcp_stats.get('last_execution', 'N/A')}")
        
        print()
        
    except Exception as e:
        print(f"{Colors.FAIL}❌ Erro ao obter estatísticas: {str(e)}{Colors.ENDC}\n")


def clear_memory():
    """Limpa memória da sessão."""
    try:
        response = requests.post(
            f"{BASE_URL}/api/v1/agent/memory/clear",
            json={"session_id": SESSION_ID},
            timeout=10
        )
        response.raise_for_status()
        print(f"\n{Colors.OKGREEN}✅ Memória da sessão limpa com sucesso!{Colors.ENDC}\n")
    except Exception as e:
        print(f"{Colors.FAIL}❌ Erro ao limpar memória: {str(e)}{Colors.ENDC}\n")


def list_tools():
    """Lista ferramentas disponíveis."""
    try:
        response = requests.get(f"{BASE_URL}/api/v1/agent/tools", timeout=10)
        response.raise_for_status()
        data = response.json()
        
        print(f"\n{Colors.HEADER}🛠️  FERRAMENTAS DISPONÍVEIS{Colors.ENDC}\n")
        
        for tool in data.get('tools', []):
            print(f"{Colors.OKGREEN}• {tool['name']}{Colors.ENDC}")
            print(f"  {tool.get('description', 'Sem descrição')[:100]}...")
            print()
        
    except Exception as e:
        print(f"{Colors.FAIL}❌ Erro ao listar ferramentas: {str(e)}{Colors.ENDC}\n")


def format_response(data: dict):
    """Formata e imprime resposta do agente."""
    if not data.get('success'):
        print(f"\n{Colors.FAIL}❌ ERRO:{Colors.ENDC}")
        print(f"{data.get('error', 'Erro desconhecido')}\n")
        return
    
    response_text = data.get('response', '')
    metadata = data.get('metadata', {})
    
    # Resposta do agente
    print(f"\n{Colors.OKBLUE}🤖 Agente:{Colors.ENDC}")
    print(f"{response_text}\n")
    
    # Metadados (opcional, comentado por padrão)
    if metadata.get('execution_time'):
        print(f"{Colors.OKCYAN}⏱️  Tempo de execução: {metadata['execution_time']:.2f}s{Colors.ENDC}")
    
    # OpenAPI JSON (se disponível)
    if data.get('open_api'):
        print(f"\n{Colors.WARNING}📋 Especificação OpenAPI disponível nos metadados{Colors.ENDC}")
    
    print()


def main():
    """Função principal do chat interativo."""
    print_header()
    
    # Verificar API
    if not check_api_health():
        sys.exit(1)
    
    print(f"{Colors.OKGREEN}💬 Começe a conversar! Digite sua mensagem e pressione Enter.{Colors.ENDC}\n")
    
    try:
        while True:
            # Input do usuário
            try:
                user_input = input(f"{Colors.BOLD}Você: {Colors.ENDC}").strip()
            except EOFError:
                print("\n")
                break
            
            if not user_input:
                continue
            
            # Comandos especiais
            if user_input.lower() in ['/sair', '/exit', '/quit']:
                print(f"\n{Colors.OKGREEN}👋 Até logo!{Colors.ENDC}\n")
                break
            
            elif user_input.lower() == '/stats':
                get_stats()
                continue
            
            elif user_input.lower() == '/clear':
                clear_memory()
                continue
            
            elif user_input.lower() == '/health':
                check_api_health()
                continue
            
            elif user_input.lower() == '/tools':
                list_tools()
                continue
            
            elif user_input.lower() in ['/help', '/ajuda']:
                print(f"\n{Colors.WARNING}Comandos disponíveis:{Colors.ENDC}")
                print(f"  /stats  - Estatísticas do agente")
                print(f"  /clear  - Limpar memória")
                print(f"  /health - Status da API")
                print(f"  /tools  - Listar ferramentas")
                print(f"  /sair   - Encerrar\n")
                continue
            
            # Enviar mensagem para o agente
            print(f"{Colors.OKCYAN}⏳ Processando...{Colors.ENDC}", end='\r')
            
            response = send_message(user_input)
            
            # Limpar linha de "Processando..."
            print(" " * 50, end='\r')
            
            # Mostrar resposta
            format_response(response)
    
    except KeyboardInterrupt:
        print(f"\n\n{Colors.OKGREEN}👋 Chat interrompido. Até logo!{Colors.ENDC}\n")
    
    except Exception as e:
        print(f"\n{Colors.FAIL}❌ Erro inesperado: {str(e)}{Colors.ENDC}\n")


if __name__ == "__main__":
    main()

