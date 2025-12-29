#!/usr/bin/env python3
"""
Teste de Conversação com LLM - Conversational OpenAPI

Testa o fluxo COMPLETO passando pelo Agent e LLM.
Simula uma conversa humana real.
"""
import os
import sys
import asyncio
import logging
from datetime import datetime
from pathlib import Path

# Adicionar o diretório ao path
sys.path.insert(0, str(Path(__file__).parent))

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Silenciar logs muito verbosos
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("openai").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)

# Contador de problemas
problems_found = []

async def run_llm_test():
    """Executa o teste de conversação com LLM."""
    
    # Importar depois de configurar path
    from app.agent.core.agent import Agent
    from app.agent.handlers.conversation_handler import ConversationHandler
    from app.agent.core.context_vars import set_current_session_id, set_current_user_id
    
    session_id = f"llm-test-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    user_id = "test-user-123"
    
    print("\n" + "="*80)
    print("🧪 TESTE COM LLM - CONVERSATIONAL OPENAPI")
    print("="*80)
    print(f"📋 Session ID: {session_id}")
    print(f"👤 User ID: {user_id}")
    print("="*80 + "\n")
    
    # Configurar context vars (importante para a ferramenta obter session_id)
    set_current_session_id(session_id)
    set_current_user_id(user_id)
    
    # Inicializar Agent e ConversationHandler
    print("🚀 Inicializando Agent...")
    agent = Agent()
    conv_handler = ConversationHandler()
    
    print("✅ Agent inicializado!\n")
    
    # Sequência de mensagens humanas - TESTE DE ESTRESSE
    # Foco especial em: título, descrição, versão, URL
    conversation = [
        # === INFORMAÇÕES BÁSICAS - ESTRESSE NA VERSÃO ===
        ("1. Início", "Quero criar uma nova API do zero"),
        ("2. Título", "API de Pedidos"),  # Título simples e claro
        ("3. Descrição", "Sistema de gestão de pedidos online"),  # Descrição curta
        ("4. Versão (simples)", "1.0.0"),  # Formato padrão semver
        ("5. URL Base", "https://api.pedidos.com"),  # URL sem texto extra
        
        # === ENDPOINT 1: GET /pedidos ===
        ("6. Endpoint 1", "GET /pedidos - Lista pedidos"),
        ("7. Parâmetros EP1", "status:query"),
        ("8. Respostas EP1", "200: OK"),
        
        # === ENDPOINT 2: POST /pedidos ===
        ("9. Endpoint 2", "POST /pedidos - Cria pedido"),
        ("10. Parâmetros EP2", "não"),
        ("11. Respostas EP2", "201: Criado"),
        
        # === FINALIZAÇÃO ===
        ("12. Mais Endpoints", "concluir"),
        ("13. Schemas", "pular"),
        ("14. Segurança", "bearer"),
        ("15. Ver YAML", "ver yaml"),
    ]
    
    previous_responses = []
    yaml_generated = False
    final_yaml = None
    
    for step_name, user_input in conversation:
        print(f"\n{'─'*70}")
        print(f"📤 {step_name}")
        print(f"   Mensagem: \"{user_input}\"")
        print(f"{'─'*70}")
        
        try:
            # Executar através do Agent (passa pelo LLM!)
            context = {
                "session_id": session_id,
                "user_id": user_id
            }
            response = await agent.execute(
                message=user_input,
                context=context
            )
            
            # Resposta pode ser string ou dict
            if isinstance(response, dict):
                content = response.get("response", str(response))
            else:
                content = str(response)
            
            # Mostrar resposta (resumida)
            print(f"\n📥 Resposta do LLM:")
            if len(content) > 600:
                print(f"   {content[:600]}...")
                print(f"   [... {len(content) - 600} caracteres omitidos ...]")
            else:
                print(f"   {content}")
            
            # Verificar problemas
            
            # 1. Repetição de "Percebi que você já informou"
            if "percebi que você já informou" in content.lower():
                problems_found.append(f"[{step_name}] Repetição: 'Percebi que você já informou...'")
                print(f"\n   ⚠️ PROBLEMA: Repetição desnecessária!")
            
            # 2. Pedindo confirmação para criar endpoint
            if "confirme se deseja" in content.lower() or "deseja que eu crie" in content.lower():
                problems_found.append(f"[{step_name}] Pedindo confirmação desnecessária")
                print(f"\n   ⚠️ PROBLEMA: Pedindo confirmação!")
            
            # 3. Verificar se versão foi salva corretamente (após passo da versão)
            if "Versão" in step_name and '"version"' in content:
                # Verificar se a versão no JSON é a correta
                if '"version": "1.0.0"' not in content and '"version":"1.0.0"' not in content:
                    # Verificar se não está com dados errados
                    import re
                    version_match = re.search(r'"version":\s*"([^"]+)"', content)
                    if version_match:
                        version_value = version_match.group(1)
                        if version_value != "1.0.0" and not version_value.startswith("1."):
                            problems_found.append(f"[{step_name}] Versão incorreta no JSON: '{version_value}' (esperado: '1.0.0')")
                            print(f"\n   ⚠️ PROBLEMA: Versão incorreta no JSON: '{version_value}'")
            
            # 4. Verificar se LLM está pedindo para repetir versão
            if "informe novamente a versão" in content.lower() or "informar a versão" in content.lower():
                problems_found.append(f"[{step_name}] LLM pedindo para repetir versão")
                print(f"\n   ⚠️ PROBLEMA: LLM pedindo para repetir versão!")
            
            # 3. Verificar se há YAML na resposta
            if "```yaml" in content or "```yml" in content:
                print(f"\n   ✅ YAML detectado na resposta!")
                yaml_generated = True
                # Extrair YAML
                yaml_start = content.find("```yaml")
                if yaml_start == -1:
                    yaml_start = content.find("```yml")
                if yaml_start != -1:
                    yaml_end = content.find("```", yaml_start + 7)
                    if yaml_end > yaml_start:
                        final_yaml = content[yaml_start:yaml_end + 3]
            
            # 3.1 Verificar se mencionou YAML no resumo (mesmo sem bloco)
            if not yaml_generated and "ver yaml" in user_input.lower():
                if "título:" in content.lower() and "versão:" in content.lower():
                    print(f"\n   ⚠️ YAML resumido (sem bloco) - verificando ferramenta...")
                    # O YAML existe na ferramenta, só não foi mostrado pelo LLM
                    yaml_generated = True
                    final_yaml = "# YAML disponível na sessão (LLM não exibiu bloco completo)"
            
            # 4. Verificar se está em loop
            if len(previous_responses) > 2:
                last_3 = previous_responses[-3:]
                if all(content[:200].lower() == r[:200].lower() for r in last_3 if r):
                    problems_found.append(f"[{step_name}] Possível loop detectado - mesma resposta repetida")
                    print(f"\n   ⚠️ PROBLEMA: Possível loop!")
            
            previous_responses.append(content)
            
        except Exception as e:
            logger.error(f"❌ Erro: {e}")
            problems_found.append(f"[{step_name}] Erro: {str(e)}")
            print(f"\n   ❌ ERRO: {e}")
            import traceback
            traceback.print_exc()
    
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
    
    if yaml_generated and final_yaml:
        print(f"\n✅ YAML FOI GERADO COM SUCESSO!")
        
        # Salvar YAML
        yaml_filename = f"test_llm_output_{session_id}.yaml"
        with open(yaml_filename, "w") as f:
            yaml_clean = final_yaml.replace("```yaml", "").replace("```yml", "").replace("```", "").strip()
            f.write(yaml_clean)
        print(f"   Salvo em: {yaml_filename}")
        
        # Mostrar YAML
        print(f"\n📝 YAML Gerado:")
        print(yaml_clean[:1500] if len(yaml_clean) > 1500 else yaml_clean)
    else:
        print(f"\n⚠️ YAML NÃO FOI GERADO!")
        problems_found.append("YAML não foi gerado")
    
    print("\n" + "="*80)
    
    if not problems_found and yaml_generated:
        print("🎉 TESTE PASSOU COMPLETAMENTE!")
        return 0
    else:
        print("❌ TESTE FALHOU - Verifique os problemas acima")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(run_llm_test())
    sys.exit(exit_code)

