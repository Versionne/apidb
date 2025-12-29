#!/usr/bin/env python3
"""
Teste de Interação Real do Usuário

Simula EXATAMENTE as interações que o usuário está fazendo no chat,
para identificar e corrigir problemas.
"""
import asyncio
import logging
import json
import sys
from datetime import datetime
from uuid import uuid4

# Configurar logging detalhado
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_user_interaction")

# Importar componentes
sys.path.insert(0, '/Users/candrecf/Documents/Appwiser/verssione-ai')


async def test_user_flow():
    """Testa o fluxo exato que o usuário está fazendo."""
    
    from app.agent.core.agent import Agent
    from app.agent.handlers.conversation_handler import ConversationHandler
    from app.agent.core.context_vars import set_current_session_id, set_current_user_id
    from app.agent.tools.conversational_openapi_tool import (
        get_session_builder,
        get_structured_response
    )
    
    # IDs de teste
    session_id = f"test-user-flow-{uuid4().hex[:8]}"
    user_id = f"user-{uuid4().hex[:8]}"
    
    logger.info("=" * 80)
    logger.info(f"🧪 TESTE DE FLUXO DO USUÁRIO")
    logger.info(f"   Session ID: {session_id}")
    logger.info(f"   User ID: {user_id}")
    logger.info("=" * 80)
    
    # Configurar contexto
    set_current_session_id(session_id)
    set_current_user_id(user_id)
    
    # Criar agente e handler
    agent = Agent()
    conversation_handler = ConversationHandler()
    
    # Sequência de mensagens que o usuário está enviando
    # FLUXO REAL:
    # basic_info: title → description → version → base_url
    # endpoints: method+path → summary → parameters → responses → (repeat ou concluir)
    # schemas: name → description → properties → required → (repeat ou concluir)
    # security: 1-4
    # finalization: 1-4
    user_messages = [
        # 1. Iniciar criação
        "Quero criar uma integração OpenAPI",
        # 2. Título (basic_info)
        "API do Carlos",
        # 3. Descrição (basic_info)
        "API para listar animais cadastrados no sistema",
        # 4. Versão (basic_info)
        "2.0.0",
        # 5. URL base (basic_info)
        "https://api.carlos.com.br",
        # 6. Primeiro endpoint (endpoints - method+path)
        "GET /animais",
        # 7. Summary/descrição do endpoint (endpoints - summary)
        "Lista todos os animais cadastrados",
        # 8. Parâmetros do endpoint (endpoints - parameters)
        "não",
        # 9. Respostas do endpoint (endpoints - responses)
        "200 e 404",
        # 10. Mais endpoints? (endpoints - novo ou concluir)
        "concluir",
        # 11. Schema - nome
        "Animal",
        # 12. Schema - descrição
        "Representa um animal cadastrado no sistema",
        # 13. Schema - propriedades
        "id:integer, nome:string, especie:string, idade:integer, ativo:boolean",
        # 14. Schema - campos obrigatórios
        "id, nome",
        # 15. Mais schemas? (concluir)
        "concluir",
        # 16. Segurança (security)
        "4",  # Nenhuma
        # 17. Ver YAML (finalization)
        "2"  # Ver YAML
    ]
    
    errors = []
    
    for i, message in enumerate(user_messages, 1):
        logger.info("-" * 60)
        logger.info(f"📤 [{i}] USUÁRIO: {message}")
        logger.info("-" * 60)
        
        try:
            # Construir contexto
            context = await conversation_handler.build_context(message, session_id)
            context["session_id"] = session_id
            context["user_id"] = user_id
            
            # Executar agente
            response = await agent.execute(message, context)
            
            # Extrair texto da resposta
            if isinstance(response, dict):
                response_text = response.get("text", str(response))
            else:
                response_text = str(response)
            
            logger.info(f"🤖 ASSISTENTE: {response_text[:500]}...")
            
            # Verificar estado do builder
            builder = get_session_builder(session_id)
            if builder:
                spec = builder.builder.get_spec()
                logger.info(f"📊 Estado atual:")
                logger.info(f"   - Step: {builder.current_step}")
                logger.info(f"   - Título: {spec.get('info', {}).get('title', 'N/A')}")
                logger.info(f"   - Descrição: {spec.get('info', {}).get('description', 'N/A')}")
                logger.info(f"   - Versão: {spec.get('info', {}).get('version', 'N/A')}")
                servers = spec.get('servers', [])
                url = servers[0].get('url', 'N/A') if servers else 'N/A'
                logger.info(f"   - URL: {url}")
                logger.info(f"   - Paths: {list(spec.get('paths', {}).keys())}")
                
                # Validar dados
                info = spec.get('info', {})
                servers = spec.get('servers', [{}])
                
                # Verificar se os dados estão nos campos corretos
                if i == 2:  # Após informar título
                    if info.get('title') != "API do Carlos":
                        errors.append(f"[{i}] Título incorreto: {info.get('title')}")
                
                if i == 3:  # Após informar descrição
                    if "animais" not in str(info.get('description', '')).lower():
                        errors.append(f"[{i}] Descrição incorreta: {info.get('description')}")
                
                if i == 4:  # Após informar versão
                    if info.get('version') != "2.0.0":
                        errors.append(f"[{i}] Versão incorreta: {info.get('version')}")
                        # Verificar se está em outro campo
                        if "2.0.0" in str(servers[0].get('url', '')):
                            errors.append(f"[{i}] CRÍTICO: Versão foi para o campo URL!")
                        if "2.0.0" in str(info.get('description', '')):
                            errors.append(f"[{i}] CRÍTICO: Versão foi para o campo descrição!")
                
                if i == 5:  # Após informar URL
                    url_check = servers[0].get('url', '') if servers else ''
                    if "carlos" not in url_check.lower() and "api" not in url_check.lower():
                        errors.append(f"[{i}] URL incorreta: {url_check}")
                
            else:
                logger.warning(f"⚠️ Nenhum builder encontrado para sessão {session_id}")
            
            # Atualizar memória
            await conversation_handler.update_memory(message, response_text, session_id)
            
            # Pequena pausa para logs
            await asyncio.sleep(0.5)
            
        except Exception as e:
            logger.error(f"❌ Erro no passo {i}: {str(e)}")
            errors.append(f"[{i}] Exceção: {str(e)}")
            import traceback
            traceback.print_exc()
    
    # Resultado final
    logger.info("=" * 80)
    logger.info("📋 RESULTADO DO TESTE")
    logger.info("=" * 80)
    
    # Verificar YAML final
    builder = get_session_builder(session_id)
    if builder:
        spec = builder.builder.get_spec()
        
        logger.info("\n📄 YAML FINAL:")
        import yaml
        yaml_output = yaml.dump(spec, default_flow_style=False, allow_unicode=True)
        logger.info(yaml_output)
        
        # Salvar YAML
        output_file = f"test_user_output_{datetime.now().strftime('%Y%m%d_%H%M%S')}.yaml"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(yaml_output)
        logger.info(f"\n💾 YAML salvo em: {output_file}")
        
        # Validar estrutura final
        logger.info("\n✅ VALIDAÇÕES:")
        
        info = spec.get('info', {})
        servers = spec.get('servers', [{}])
        paths = spec.get('paths', {})
        
        validations = [
            ("Título correto", info.get('title') == "API do Carlos"),
            ("Descrição contém 'animais'", "animais" in str(info.get('description', '')).lower()),
            ("Versão é 2.0.0", info.get('version') == "2.0.0"),
            ("URL contém 'carlos'", "carlos" in str(servers[0].get('url', '')).lower() if servers else False),
            ("Endpoint /animais existe", "/animais" in paths),
        ]
        
        for name, passed in validations:
            status = "✅" if passed else "❌"
            logger.info(f"   {status} {name}")
            if not passed:
                errors.append(f"Validação falhou: {name}")
    
    if errors:
        logger.error("\n❌ ERROS ENCONTRADOS:")
        for error in errors:
            logger.error(f"   - {error}")
        return False
    else:
        logger.info("\n🎉 TODOS OS TESTES PASSARAM!")
        return True


if __name__ == "__main__":
    success = asyncio.run(test_user_flow())
    sys.exit(0 if success else 1)

