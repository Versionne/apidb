#!/usr/bin/env python3
"""
Teste Direto de Conversação - Conversational OpenAPI

Testa diretamente as classes Python sem passar pela API HTTP.
Simula uma conversa humana real para validar o fluxo completo.
"""
import os
import sys
import json
import asyncio
import logging
from datetime import datetime
from pathlib import Path

# Adicionar o diretório ao path
sys.path.insert(0, str(Path(__file__).parent))

# Configurar logging antes de importar módulos
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Configurar variáveis de ambiente necessárias
os.environ.setdefault("LLM_PROVIDER", "openai")
os.environ.setdefault("OPENAI_MODEL", "gpt-4.1-mini")

logger = logging.getLogger(__name__)

# Contador de problemas
problems_found = []

def run_test():
    """Executa o teste de conversação direta."""
    from app.agent.core.openapi_builder import ConversationalOpenAPIBuilder, OpenAPIBuilder
    
    session_id = f"test-direct-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    
    print("\n" + "="*80)
    print("🧪 TESTE DIRETO - CONVERSATIONAL OPENAPI BUILDER")
    print("="*80)
    print(f"📋 Session ID: {session_id}")
    print("="*80 + "\n")
    
    # Criar builder diretamente
    conv_builder = ConversationalOpenAPIBuilder()
    
    # Sequência de mensagens humanas
    conversation = [
        ("1. Título", "API de Produtos da Loja"),
        ("2. Descrição", "Uma API para gerenciar o catálogo de produtos da minha loja online"),
        ("3. Versão", "1.0.0"),
        ("4. URL Base", "https://api.minhaloja.com.br"),
        ("5. Primeiro Endpoint", "GET /produtos - Lista todos os produtos"),
        ("6. Parâmetros", "não"),
        ("7. Respostas", "200: Lista de produtos retornada com sucesso"),
        ("8. Segundo Endpoint", "POST /produtos - Cria um novo produto"),
        ("9. Parâmetros POST", "não"),
        ("10. Respostas POST", "201: Produto criado com sucesso"),
        ("11. Mais Endpoints", "concluir"),
        ("12. Schemas", "pular"),
        ("13. Segurança", "bearer"),
    ]
    
    previous_questions = []
    yaml_generated = False
    
    for step_name, user_input in conversation:
        print(f"\n{'─'*60}")
        print(f"📤 {step_name}")
        print(f"   Entrada: \"{user_input}\"")
        print(f"   Step Atual: {conv_builder.current_step}")
        print(f"{'─'*60}")
        
        # Processar entrada
        response = conv_builder.process_answer(user_input)
        
        print(f"\n📥 Resposta:")
        print(f"   {response[:300]}..." if len(response) > 300 else f"   {response}")
        
        # Verificar problemas
        
        # 1. Verificar repetição de "Percebi que você já informou"
        if "percebi que você já informou" in response.lower():
            problems_found.append(f"[{step_name}] Repetição: 'Percebi que você já informou...'")
            print(f"   ⚠️ PROBLEMA: Repetição desnecessária!")
        
        # 2. Verificar se está pedindo confirmação para endpoint
        if "confirme se deseja" in response.lower() or "deseja que eu crie" in response.lower():
            problems_found.append(f"[{step_name}] Pedindo confirmação desnecessária")
            print(f"   ⚠️ PROBLEMA: Pedindo confirmação!")
        
        # 3. Verificar pergunta repetida (ignorar perguntas comuns de fluxo multi-endpoint)
        common_flow_questions = ["parâmetros", "códigos de resposta", "próximo endpoint"]
        is_flow_question = any(q in response.lower() for q in common_flow_questions)
        
        if not is_flow_question:
            for prev in previous_questions[-3:]:
                if prev and response[:100].lower() == prev[:100].lower():
                    problems_found.append(f"[{step_name}] Pergunta repetida")
                    print(f"   ⚠️ PROBLEMA: Pergunta repetida!")
        
        previous_questions.append(response)
        
        # Verificar se finalizou (chegou ao fim do fluxo ou step == finalization)
        if conv_builder.current_step == "finalization" or "especificação está completa" in response.lower():
            print(f"\n✅ Conversa em fase de finalização!")
            # Não break ainda, queremos ver o resultado
    
    # Mostrar estado final
    print(f"\n{'='*60}")
    print(f"📊 ESTADO FINAL")
    print(f"{'='*60}")
    print(f"   Current Step: {conv_builder.current_step}")
    print(f"   Endpoints: {len(conv_builder.builder.spec.get('paths', {}))}")
    
    # Gerar JSON e YAML
    spec = conv_builder.builder.get_spec()
    
    print(f"\n📄 JSON OpenAPI:")
    json_output = json.dumps(spec, indent=2, ensure_ascii=False)
    print(json_output[:1000] + "..." if len(json_output) > 1000 else json_output)
    
    # Gerar YAML
    import yaml
    yaml_output = yaml.dump(spec, default_flow_style=False, allow_unicode=True, sort_keys=False)
    
    print(f"\n📝 YAML OpenAPI:")
    print(yaml_output[:1500] + "..." if len(yaml_output) > 1500 else yaml_output)
    
    # Salvar YAML
    yaml_filename = f"test_output_{session_id}.yaml"
    with open(yaml_filename, "w") as f:
        f.write(yaml_output)
    print(f"\n✅ YAML salvo em: {yaml_filename}")
    yaml_generated = True
    
    # Resumo
    print("\n" + "="*80)
    print("📊 RESUMO DO TESTE")
    print("="*80)
    
    if problems_found:
        print(f"\n❌ {len(problems_found)} PROBLEMAS ENCONTRADOS:")
        for i, problem in enumerate(problems_found, 1):
            print(f"   {i}. {problem}")
    else:
        print("\n✅ NENHUM PROBLEMA ENCONTRADO!")
    
    # Verificar se YAML tem conteúdo válido
    paths = spec.get("paths", {})
    info = spec.get("info", {})
    
    # Contar total de métodos (endpoints)
    total_methods = sum(len([k for k in path_data.keys() if k in ['get', 'post', 'put', 'delete', 'patch']]) 
                       for path_data in paths.values())
    
    print(f"\n📈 Validação do YAML:")
    print(f"   - Título: {info.get('title', 'N/A')}")
    print(f"   - Descrição: {info.get('description', 'N/A')[:50]}...")
    print(f"   - Versão: {info.get('version', 'N/A')}")
    print(f"   - Paths: {len(paths)}")
    print(f"   - Total de Métodos: {total_methods}")
    print(f"   - Paths: {list(paths.keys())}")
    print(f"   - Segurança: {list(spec.get('components', {}).get('securitySchemes', {}).keys())}")
    
    if total_methods >= 1 and info.get("title") and info.get("version"):
        print(f"\n✅ YAML VÁLIDO!")
    else:
        print(f"\n⚠️ YAML PODE ESTAR INCOMPLETO!")
        problems_found.append("YAML incompleto")
    
    print("\n" + "="*80)
    
    if not problems_found and yaml_generated:
        print("🎉 TESTE PASSOU COMPLETAMENTE!")
        return 0
    else:
        print("❌ TESTE FALHOU - Verifique os problemas acima")
        return 1

if __name__ == "__main__":
    sys.exit(run_test())

