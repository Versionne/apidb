#!/usr/bin/env python3
"""
🧪 Script de Teste - Chat Conversacional para Geração de YAML

Este script testa manualmente o fluxo conversacional de criação de OpenAPI,
com logs detalhados em cada etapa para análise de erros.

Uso:
    python test_conversational_yaml.py

    # Com modo interativo (pausas entre etapas)
    python test_conversational_yaml.py --interactive

    # Com log em arquivo
    python test_conversational_yaml.py --log-file=test_output.log
"""

import asyncio
import logging
import sys
import json
import argparse
from datetime import datetime
from typing import Optional

# Configurar logging ANTES de importar módulos da aplicação
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s | %(name)s | %(levelname)s | %(message)s',
    datefmt='%H:%M:%S'
)

# Logger específico para o chat_debug (mesmo usado no agent.py)
chat_logger = logging.getLogger("chat_debug")
chat_logger.setLevel(logging.DEBUG)

# Logger deste script
test_logger = logging.getLogger("test_conversational")
test_logger.setLevel(logging.DEBUG)


class Colors:
    """Cores ANSI para terminal."""
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'


def print_step(step_num: int, title: str, action: str):
    """Imprime cabeçalho de etapa formatado."""
    print(f"\n{Colors.HEADER}{'='*80}{Colors.ENDC}")
    print(f"{Colors.BOLD}{Colors.CYAN}📌 ETAPA {step_num}: {title}{Colors.ENDC}")
    print(f"{Colors.YELLOW}   ➡️  ACTION: {action}{Colors.ENDC}")
    print(f"{Colors.HEADER}{'='*80}{Colors.ENDC}\n")


def print_response(response: str, max_lines: int = 30):
    """Imprime resposta formatada."""
    print(f"\n{Colors.GREEN}📤 RESPOSTA:{Colors.ENDC}")
    lines = response.split('\n')
    for i, line in enumerate(lines[:max_lines]):
        print(f"   {line}")
    if len(lines) > max_lines:
        print(f"   {Colors.YELLOW}... (+{len(lines) - max_lines} linhas){Colors.ENDC}")


def print_json_preview(data: dict, title: str = "JSON Preview"):
    """Imprime preview de JSON."""
    print(f"\n{Colors.BLUE}📋 {title}:{Colors.ENDC}")
    json_str = json.dumps(data, indent=2, ensure_ascii=False)
    lines = json_str.split('\n')
    for line in lines[:20]:
        print(f"   {line}")
    if len(lines) > 20:
        print(f"   {Colors.YELLOW}... (+{len(lines) - 20} linhas){Colors.ENDC}")


async def test_conversational_flow(interactive: bool = False):
    """
    Testa o fluxo completo de criação conversacional de OpenAPI.
    
    Args:
        interactive: Se True, pausa entre etapas para análise manual
    """
    # Importar módulos da aplicação DEPOIS de configurar logging
    from app.agent.tools.conversational_openapi_tool import (
        conversational_openapi_tool,
        get_structured_response,
        _conversational_builders
    )
    from app.agent.core.context_vars import set_current_session_id, set_current_user_id
    
    session_id = f"test-yaml-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    user_id = "test-user-001"
    
    print(f"\n{Colors.HEADER}{'#'*80}{Colors.ENDC}")
    print(f"{Colors.BOLD}{Colors.CYAN}🧪 TESTE DE FLUXO CONVERSACIONAL - GERAÇÃO DE YAML{Colors.ENDC}")
    print(f"{Colors.HEADER}{'#'*80}{Colors.ENDC}")
    print(f"\n{Colors.BLUE}📍 Session ID: {session_id}{Colors.ENDC}")
    print(f"{Colors.BLUE}👤 User ID: {user_id}{Colors.ENDC}")
    print(f"{Colors.BLUE}⏰ Início: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}{Colors.ENDC}\n")
    
    # Configurar contexto
    set_current_session_id(session_id)
    set_current_user_id(user_id)
    
    # Lista de etapas do teste
    test_steps = [
        # Etapa 1: Iniciar sessão
        {
            "step": 1,
            "title": "Iniciar nova sessão conversacional",
            "action": "start",
            "user_input": "Quero criar uma API para gerenciamento de tarefas",
        },
        # Etapa 2: Informar título da API
        {
            "step": 2,
            "title": "Informar título da API",
            "action": "continue",
            "user_input": "API de Gerenciamento de Tarefas",
        },
        # Etapa 3: Informar descrição
        {
            "step": 3,
            "title": "Informar descrição da API",
            "action": "continue",
            "user_input": "API REST para criar, listar, atualizar e deletar tarefas de um sistema de produtividade",
        },
        # Etapa 4: Informar versão
        {
            "step": 4,
            "title": "Informar versão",
            "action": "continue",
            "user_input": "1.0.0",
        },
        # Etapa 5: Informar URL do servidor
        {
            "step": 5,
            "title": "Informar URL do servidor",
            "action": "continue",
            "user_input": "https://api.tarefas.exemplo.com",
        },
        # Etapa 6: Adicionar primeiro endpoint (GET /tasks com descrição)
        {
            "step": 6,
            "title": "Criar endpoint de listar tarefas",
            "action": "continue",
            "user_input": "GET /tasks - Lista todas as tarefas",
        },
        # Etapa 7: Parâmetros do GET /tasks (não tem)
        {
            "step": 7,
            "title": "Parâmetros do GET /tasks",
            "action": "continue",
            "user_input": "não",
        },
        # Etapa 8: Respostas do GET /tasks
        {
            "step": 8,
            "title": "Respostas do GET /tasks",
            "action": "continue",
            "user_input": "200:Lista de tarefas retornada com sucesso, 500:Erro interno do servidor",
        },
        # Etapa 9: Adicionar segundo endpoint (POST /tasks)
        {
            "step": 9,
            "title": "Criar endpoint POST /tasks",
            "action": "continue",
            "user_input": "POST /tasks - Cria uma nova tarefa",
        },
        # Etapa 10: Parâmetros do POST /tasks (não tem, vai no body)
        {
            "step": 10,
            "title": "Parâmetros do POST /tasks",
            "action": "continue",
            "user_input": "não",
        },
        # Etapa 11: Respostas do POST /tasks
        {
            "step": 11,
            "title": "Respostas do POST /tasks",
            "action": "continue",
            "user_input": "201:Tarefa criada com sucesso, 400:Dados inválidos",
        },
        # Etapa 12: Finalizar endpoints
        {
            "step": 12,
            "title": "Finalizar endpoints",
            "action": "continue",
            "user_input": "concluir",
        },
        # Etapa 13: Pular schemas
        {
            "step": 13,
            "title": "Pular schemas",
            "action": "continue",
            "user_input": "pular",
        },
        # Etapa 14: Autenticação - Bearer Token (opção 2)
        {
            "step": 14,
            "title": "Configurar autenticação",
            "action": "continue",
            "user_input": "2",
        },
        # Etapa 15: Finalização - Ver JSON (opção 1)
        {
            "step": 15,
            "title": "Finalização - Ver JSON",
            "action": "continue",
            "user_input": "1",
        },
        # Etapa 16: Ver status
        {
            "step": 16,
            "title": "Verificar status do progresso",
            "action": "status",
            "user_input": "status",
        },
        # Etapa 17: Obter YAML via action direta
        {
            "step": 17,
            "title": "Obter especificação YAML",
            "action": "get_yaml",
            "user_input": "ver yaml",
        },
    ]
    
    results = []
    
    for step_data in test_steps:
        step_num = step_data["step"]
        title = step_data["title"]
        action = step_data["action"]
        user_input = step_data["user_input"]
        
        print_step(step_num, title, action)
        
        test_logger.info(f"=" * 60)
        test_logger.info(f"🔵 ETAPA {step_num}: {title}")
        test_logger.info(f"   ACTION: {action}")
        test_logger.info(f"   USER_INPUT: {user_input}")
        test_logger.info(f"=" * 60)
        
        print(f"{Colors.CYAN}📝 Input do usuário: {user_input}{Colors.ENDC}")
        
        try:
            # Chamar a ferramenta conversacional
            response = await conversational_openapi_tool(
                user_input=user_input,
                action=action,
                session_id=session_id
            )
            
            # Obter dados estruturados do cache
            structured_data = get_structured_response(session_id)
            
            # Log dos resultados
            test_logger.info(f"✅ Resposta recebida com sucesso")
            
            if structured_data:
                cached_action = structured_data.get("action", "N/A")
                test_logger.info(f"📦 Action no cache: {cached_action}")
                
                if cached_action != action:
                    test_logger.warning(f"⚠️ ACTION MISMATCH! Esperado: {action}, Cache: {cached_action}")
                    print(f"{Colors.RED}⚠️ ATENÇÃO: Action esperada ({action}) diferente do cache ({cached_action}){Colors.ENDC}")
            
            # Imprimir resposta
            print_response(response)
            
            # Mostrar OpenAPI se disponível
            if structured_data and "open_api" in structured_data:
                stats = structured_data.get("open_api", {}).get("info", {})
                paths_count = len(structured_data.get("open_api", {}).get("paths", {}))
                print(f"\n{Colors.BLUE}📊 OpenAPI Stats: Título={stats.get('title', 'N/A')}, Paths={paths_count}{Colors.ENDC}")
            
            # Salvar resultado
            results.append({
                "step": step_num,
                "action": action,
                "success": True,
                "cached_action": structured_data.get("action") if structured_data else None,
                "response_preview": response[:200] if response else None
            })
            
        except Exception as e:
            test_logger.error(f"❌ Erro na etapa {step_num}: {str(e)}")
            print(f"{Colors.RED}❌ ERRO: {str(e)}{Colors.ENDC}")
            
            results.append({
                "step": step_num,
                "action": action,
                "success": False,
                "error": str(e)
            })
        
        # Pausa interativa se solicitado
        if interactive:
            input(f"\n{Colors.YELLOW}⏸️  Pressione ENTER para continuar...{Colors.ENDC}")
    
    # ==================== RESUMO FINAL ====================
    print(f"\n{Colors.HEADER}{'#'*80}{Colors.ENDC}")
    print(f"{Colors.BOLD}{Colors.CYAN}📊 RESUMO DO TESTE{Colors.ENDC}")
    print(f"{Colors.HEADER}{'#'*80}{Colors.ENDC}\n")
    
    success_count = sum(1 for r in results if r["success"])
    fail_count = len(results) - success_count
    
    print(f"{Colors.GREEN}✅ Etapas com sucesso: {success_count}/{len(results)}{Colors.ENDC}")
    if fail_count > 0:
        print(f"{Colors.RED}❌ Etapas com erro: {fail_count}/{len(results)}{Colors.ENDC}")
    
    print(f"\n{Colors.BLUE}📋 Detalhes por etapa:{Colors.ENDC}")
    for r in results:
        status = "✅" if r["success"] else "❌"
        action_match = ""
        if r.get("cached_action") and r["cached_action"] != r["action"]:
            action_match = f" {Colors.RED}(cache: {r['cached_action']}){Colors.ENDC}"
        print(f"   {status} Etapa {r['step']}: action={r['action']}{action_match}")
    
    # Verificar builder final
    if session_id in _conversational_builders:
        builder = _conversational_builders[session_id]
        final_stats = builder.builder.get_stats()
        
        print(f"\n{Colors.BLUE}📋 Especificação Final:{Colors.ENDC}")
        print(f"   Título: {final_stats.get('title', 'N/A')}")
        print(f"   Versão: {final_stats.get('version', 'N/A')}")
        print(f"   Endpoints: {final_stats.get('endpoints_count', 0)}")
        print(f"   Schemas: {final_stats.get('schemas_count', 0)}")
        
        # Salvar YAML em arquivo
        yaml_content = builder.builder.get_yaml()
        yaml_filename = f"test_output_{session_id}.yaml"
        
        with open(yaml_filename, 'w', encoding='utf-8') as f:
            f.write(yaml_content)
        
        print(f"\n{Colors.GREEN}💾 YAML salvo em: {yaml_filename}{Colors.ENDC}")
    
    print(f"\n{Colors.CYAN}⏰ Fim: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}{Colors.ENDC}")
    print(f"{Colors.HEADER}{'#'*80}{Colors.ENDC}\n")
    
    return results


async def test_single_action(action: str, user_input: str, session_id: Optional[str] = None):
    """
    Testa uma única ação do chat conversacional.
    
    Args:
        action: Ação a ser executada (start, continue, status, get_json, get_yaml, etc)
        user_input: Input do usuário
        session_id: ID da sessão (opcional)
    """
    from app.agent.tools.conversational_openapi_tool import conversational_openapi_tool, get_structured_response
    from app.agent.core.context_vars import set_current_session_id, set_current_user_id
    
    if session_id is None:
        session_id = f"test-single-{datetime.now().strftime('%H%M%S')}"
    
    set_current_session_id(session_id)
    set_current_user_id("test-user")
    
    print(f"\n{Colors.HEADER}{'='*60}{Colors.ENDC}")
    print(f"{Colors.BOLD}🧪 Teste de Ação Única{Colors.ENDC}")
    print(f"{Colors.CYAN}   Session: {session_id}{Colors.ENDC}")
    print(f"{Colors.YELLOW}   Action: {action}{Colors.ENDC}")
    print(f"{Colors.BLUE}   Input: {user_input}{Colors.ENDC}")
    print(f"{Colors.HEADER}{'='*60}{Colors.ENDC}\n")
    
    test_logger.info(f"🔵 Teste único - Action: {action}, Input: {user_input}")
    
    try:
        response = await conversational_openapi_tool(
            user_input=user_input,
            action=action,
            session_id=session_id
        )
        
        structured_data = get_structured_response(session_id)
        
        print_response(response)
        
        if structured_data:
            print(f"\n{Colors.GREEN}📦 Dados estruturados disponíveis{Colors.ENDC}")
            print(f"   Action no cache: {structured_data.get('action', 'N/A')}")
            
            if "open_api" in structured_data:
                print_json_preview(structured_data["open_api"], "OpenAPI Spec")
        
        return response
        
    except Exception as e:
        test_logger.error(f"❌ Erro: {str(e)}")
        print(f"{Colors.RED}❌ ERRO: {str(e)}{Colors.ENDC}")
        raise


def main():
    """Função principal."""
    parser = argparse.ArgumentParser(
        description="Teste do fluxo conversacional de criação de OpenAPI"
    )
    parser.add_argument(
        "--interactive", "-i",
        action="store_true",
        help="Modo interativo (pausa entre etapas)"
    )
    parser.add_argument(
        "--log-file", "-l",
        type=str,
        default=None,
        help="Arquivo para salvar logs"
    )
    parser.add_argument(
        "--single-action", "-s",
        type=str,
        default=None,
        help="Testar uma única ação (start, continue, status, get_json, get_yaml)"
    )
    parser.add_argument(
        "--input", "-u",
        type=str,
        default="teste",
        help="Input do usuário para teste de ação única"
    )
    parser.add_argument(
        "--session-id",
        type=str,
        default=None,
        help="ID da sessão para reutilizar"
    )
    
    args = parser.parse_args()
    
    # Configurar log em arquivo se solicitado
    if args.log_file:
        file_handler = logging.FileHandler(args.log_file, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(logging.Formatter(
            '%(asctime)s | %(name)s | %(levelname)s | %(message)s'
        ))
        logging.getLogger().addHandler(file_handler)
        chat_logger.addHandler(file_handler)
        test_logger.addHandler(file_handler)
        print(f"{Colors.GREEN}📝 Logs serão salvos em: {args.log_file}{Colors.ENDC}")
    
    try:
        if args.single_action:
            # Modo de teste único
            asyncio.run(test_single_action(
                action=args.single_action,
                user_input=args.input,
                session_id=args.session_id
            ))
        else:
            # Teste completo
            asyncio.run(test_conversational_flow(interactive=args.interactive))
            
    except KeyboardInterrupt:
        print(f"\n{Colors.YELLOW}⚠️ Teste interrompido pelo usuário{Colors.ENDC}")
        sys.exit(1)
    except Exception as e:
        print(f"\n{Colors.RED}❌ Erro fatal: {str(e)}{Colors.ENDC}")
        test_logger.exception("Erro fatal no teste")
        sys.exit(1)


if __name__ == "__main__":
    main()

