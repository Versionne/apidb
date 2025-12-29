"""
Ferramenta Conversacional para Construção de OpenAPI

Integra o OpenAPIBuilder com o sistema de agentes LangChain.
"""
import logging
import json
import os
import tempfile
from typing import Dict, Any, Optional
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.agent.core.openapi_builder import ConversationalOpenAPIBuilder

logger = logging.getLogger(__name__)

# Diretório para cache persistente de sessões
_SESSION_CACHE_DIR = os.path.join(tempfile.gettempdir(), "verssione_sessions")
os.makedirs(_SESSION_CACHE_DIR, exist_ok=True)

# Instância global do builder conversacional (singleton por sessão)
_conversational_builders: Dict[str, ConversationalOpenAPIBuilder] = {}

# Cache global para dados estruturados das últimas respostas
_structured_responses_cache: Dict[str, dict] = {}


def _get_session_cache_path(session_id: str) -> str:
    """Retorna o caminho do arquivo de cache para uma sessão."""
    return os.path.join(_SESSION_CACHE_DIR, f"{session_id}.json")


def _save_session_to_disk(session_id: str, builder: ConversationalOpenAPIBuilder) -> None:
    """Salva a sessão em disco para persistência entre hot reloads."""
    try:
        cache_data = {
            "spec": builder.builder.spec,
            "current_step": builder.current_step,
            # Salvar atributos opcionais se existirem
            "_endpoints_started": getattr(builder, '_endpoints_started', False),
            "_schemas_started": getattr(builder, '_schemas_started', False),
            "current_endpoint_data": getattr(builder, 'current_endpoint_data', {}),
            "current_schema_data": getattr(builder, 'current_schema_data', {}),
        }
        cache_path = _get_session_cache_path(session_id)

        # Garantir que o diretório existe
        os.makedirs(os.path.dirname(cache_path), exist_ok=True)

        # Salvar com flush e fsync para garantir persistência imediata
        with open(cache_path, 'w') as f:
            json.dump(cache_data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())

        # Log detalhado para diagnóstico - contar endpoints (path + method), não apenas paths
        paths = builder.builder.spec.get("paths", {})
        endpoints_count = sum(len(methods) for methods in paths.values())
        paths_count = len(paths)
        logger.info(f"💾 SESSÃO SALVA: {session_id} ({endpoints_count} endpoints em {paths_count} paths) -> {cache_path}")
    except Exception as e:
        logger.error(f"❌ FALHA AO SALVAR SESSÃO {session_id}: {e}", exc_info=True)


def _load_session_from_disk(session_id: str) -> Optional[ConversationalOpenAPIBuilder]:
    """Carrega a sessão do disco se existir."""
    try:
        cache_path = _get_session_cache_path(session_id)
        logger.debug(f"📂 Tentando carregar sessão de: {cache_path}")

        if os.path.exists(cache_path):
            with open(cache_path, 'r') as f:
                cache_data = json.load(f)

            # Reconstruir o builder
            builder = ConversationalOpenAPIBuilder()
            builder.builder.spec = cache_data.get("spec", {})
            builder.current_step = cache_data.get("current_step", "basic_info")
            # Restaurar atributos opcionais
            builder._endpoints_started = cache_data.get("_endpoints_started", False)
            builder._schemas_started = cache_data.get("_schemas_started", False)
            builder.current_endpoint_data = cache_data.get("current_endpoint_data", {})
            builder.current_schema_data = cache_data.get("current_schema_data", {})

            endpoints_count = len(builder.builder.spec.get("paths", {}))
            logger.info(f"📂 SESSÃO CARREGADA: {session_id} ({endpoints_count} endpoints) <- {cache_path}")
            return builder
        else:
            logger.warning(f"📂 Arquivo não existe: {cache_path}")
    except Exception as e:
        logger.error(f"❌ FALHA AO CARREGAR SESSÃO {session_id}: {e}", exc_info=True)
    return None


class ConversationalOpenAPIInput(BaseModel):
    """Schema de entrada para a ferramenta conversacional."""
    session_id: Optional[str] = Field(
        default=None, 
        description="ID da sessão de conversa (opcional - será obtido automaticamente do contexto se não fornecido)"
    )
    user_input: str = Field(description="Entrada do usuário (resposta ou comando)")
    action: str = Field(
        default="continue",
        description="Ação: 'start' (iniciar nova), 'continue' (continuar), 'reset' (reiniciar), 'status' (ver progresso), 'get_json' (ver JSON), 'get_yaml' (ver YAML), 'integrate' (processar com IA após confirmação)"
    )


async def conversational_openapi_tool(
    user_input: str,
    action: str = "continue",
    session_id: Optional[str] = None
) -> str:
    """
    Ferramenta conversacional para construir especificações OpenAPI.
    
    Args:
        user_input: Entrada do usuário
        action: Ação a ser executada
        session_id: ID único da sessão (opcional - será obtido do contexto se não fornecido)
        
    Returns:
        Resposta formatada para o usuário
    """
    try:
        # Se session_id não foi fornecido, obter do contexto
        if session_id is None:
            from app.agent.core.context_vars import get_current_session_id
            session_id = get_current_session_id()
            if session_id is None:
                logger.error("❌ session_id não fornecido e não disponível no contexto")
                return "❌ Ocorreu um problema. Por favor, tente novamente."
        
        logger.info(f"🗣️ Conversational OpenAPI - Session: {session_id}, Action: {action}")
        
        # Gerenciar instância do builder
        if session_id not in _conversational_builders:
            # Sessão não existe - criar nova
            _conversational_builders[session_id] = ConversationalOpenAPIBuilder()
            logger.info(f"🆕 Nova sessão criada: {session_id}")
            
            # Sincronizar com SessionContext se existir
            _sync_with_session_context(session_id, _conversational_builders[session_id])
        elif action == "start":
            # ⚠️ Sessão já existe mas LLM chamou start novamente
            # NÃO resetar - preservar dados existentes e converter para continue
            existing_builder = _conversational_builders[session_id]
            current_step = existing_builder.current_step
            paths_count = len(existing_builder.builder.spec.get("paths", {}))
            
            logger.warning(f"⚠️ action='start' chamado mas sessão {session_id} já existe (step={current_step}, paths={paths_count})")
            logger.info(f"🔄 Convertendo action='start' para 'continue' para preservar dados")
            
            # Restaurar estado do SessionContext se necessário
            _sync_with_session_context(session_id, existing_builder)
            
            # Converter para continue para não perder o progresso
            action = "continue"
            
        elif action == "reset":
            _conversational_builders[session_id] = ConversationalOpenAPIBuilder()
            # Limpar estado no SessionContext também
            _clear_session_openapi_state(session_id)

            current_json = _conversational_builders[session_id].builder.get_spec()

            # Armazenar dados estruturados no cache
            _structured_responses_cache[session_id] = {
                "response": "🔄 **Sessão reiniciada!** Vamos começar do zero.",
                "next_question": _conversational_builders[session_id].get_next_question(),
                "open_api": current_json,
                "action": "reset",
                "session_id": session_id
            }

            return f"""🔄 **Sessão reiniciada!** Vamos começar do zero.

{_conversational_builders[session_id].get_next_question()}

**📄 JSON OpenAPI Atual:**
```json
{_conversational_builders[session_id].builder.get_json(indent=2)}
```"""
            
        builder = _conversational_builders[session_id]
        
        # Processar ações especiais
        if action == "status":
            progress = builder.get_progress()

            # Armazenar dados estruturados no cache
            _structured_responses_cache[session_id] = {
                "response": "📊 **Status da Construção OpenAPI**",
                "progress": {
                    "percentage": progress['progress_percentage'],
                    "current_step": progress['current_step'],
                    "completed_steps": progress['completed_steps'],
                    "remaining_steps": progress['remaining_steps']
                },
                "stats": progress['stats'],
                "next_question": builder.get_next_question(),
                "open_api": builder.builder.get_spec(),
                "action": "status",
                "session_id": session_id
            }

            return f"""📊 **Status da Construção OpenAPI**

**Progresso:** {progress['progress_percentage']:.1f}%
**Etapa Atual:** {progress['current_step']}
**Etapas Concluídas:** {', '.join(progress['completed_steps'])}
**Próximas Etapas:** {', '.join(progress['remaining_steps'])}

**Estatísticas:**
- Título: {progress['stats']['title']}
- Endpoints: {progress['stats']['endpoints_count']}
- Schemas: {progress['stats']['schemas_count']}
- Tags: {progress['stats']['tags_count']}

**Próxima Pergunta:**
{builder.get_next_question()}

**📄 JSON OpenAPI Atual:**
```json
{builder.builder.get_json(indent=2)}
```"""
        
        # Processar entrada normal
        if action == "start":
            # Obter JSON atual (mesmo que vazio inicialmente)
            current_json = builder.builder.get_spec()

            # Armazenar dados estruturados no cache
            _structured_responses_cache[session_id] = {
                "response": """🤖 **Assistente de Criação OpenAPI Ativado!**

Vou te ajudar a criar uma especificação OpenAPI completa através de perguntas simples.

**Processo:**
1. 📝 Informações básicas da API
2. 🔗 Definição de endpoints
3. 📋 Schemas de dados
4. 🔐 Configuração de segurança
5. 🎉 Finalização

""",
                "next_question": builder.get_next_question(),
                "open_api": current_json,
                "action": "start",
                "session_id": session_id
            }

            return f"""🤖 **Assistente de Criação OpenAPI Ativado!**

Vou te ajudar a criar uma especificação OpenAPI completa através de perguntas simples.

**Processo:**
1. 📝 Informações básicas da API
2. 🔗 Definição de endpoints
3. 📋 Schemas de dados
4. 🔐 Configuração de segurança
5. 🎉 Finalização

{builder.get_next_question()}

**📄 JSON OpenAPI Atual:**
```json
{builder.builder.get_json(indent=2)}
```"""
        
        elif action == "continue":
            # ✅ DETECTAR SE USUÁRIO CONFIRMOU INTEGRAÇÃO COM "SIM"
            # Verificar se estamos aguardando confirmação de integração
            cached_response = _structured_responses_cache.get(session_id, {})
            if cached_response.get("awaiting_integration_confirmation"):
                # Usuário estava na pergunta "Deseja processar com IA?"
                if user_input.strip().lower() in ["sim", "yes", "s", "y", "confirmar", "ok"]:
                    logger.info(f"✅ Usuário confirmou integração com '{user_input}'. Redirecionando para action='integrate'")
                    # Redirecionar para action="integrate"
                    return await conversational_openapi_tool(
                        session_id=session_id,
                        user_input="processar",  # Input irrelevante para integrate
                        action="integrate"
                    )
                elif user_input.strip().lower() in ["não", "nao", "no", "n", "cancelar"]:
                    logger.info(f"❌ Usuário recusou integração com '{user_input}'")
                    # Limpar flag e retornar mensagem
                    _structured_responses_cache[session_id]["awaiting_integration_confirmation"] = False
                    return "✅ Ok! A especificação foi criada mas não será processada com IA.\n\nVocê pode:\n- Baixar o JSON/YAML manualmente\n- Usar as ferramentas de status para visualizar\n- Criar uma nova especificação"
            
            # Processar resposta do usuário
            response = builder.process_answer(user_input)

            # Sempre incluir JSON atual na resposta
            current_json = builder.builder.get_spec()

            # Salvar estado no SessionContext após cada atualização
            _save_to_session_context(session_id, builder)

            # ✅ DETECTAR SE O BUILDER RETORNOU JSON/YAML NA FINALIZATION
            # Se retornou "Processo concluído!" com JSON/YAML, redirecionar para get_json/get_yaml
            if "🎉 **Processo concluído!**" in response:
                logger.info(f"🔀 Detectado conclusão da especificação. Redirecionando para visualização interativa.")
                
                # Detectar se é JSON ou YAML
                if "**Especificação OpenAPI em JSON:**" in response:
                    # Redirecionar para get_json (que mostra JSON + pergunta sobre processamento IA)
                    logger.info(f"📄 Redirecionando para action='get_json' para sessão: {session_id}")
                    spec_stats = builder.builder.get_stats()
                    
                    _structured_responses_cache[session_id] = {
                        "response": "📄 **Especificação OpenAPI em JSON**",
                        "open_api": current_json,
                        "formatted_json": builder.builder.get_json(indent=2),
                        "action": "get_json",
                        "session_id": session_id,
                        "awaiting_integration_confirmation": True
                    }

                    return f"""📄 **Especificação OpenAPI em JSON:**

```json
{builder.builder.get_json(indent=2)}
```

🎯 **Resumo da Especificação:**
- **Título:** {spec_stats.get('title', 'N/A')}
- **Versão:** {spec_stats.get('version', 'N/A')}
- **Endpoints:** {spec_stats.get('endpoints_count', 0)} paths
- **Schemas:** {spec_stats.get('schemas_count', 0)} componentes

💡 **Deseja processar esta especificação com IA e gerar a integração?**

Com o processamento IA, você terá:
✨ Detecção automática de autenticação
✨ Identificação de padrões de paginação
✨ Sugestão de chaves primárias
✨ YAML customizado salvo no Qdrant
✨ Integração disponível na aba "Connections"

**Responda "sim" para processar ou "não" para apenas visualizar.**"""
                    
                elif "**Especificação OpenAPI em YAML:**" in response:
                    # Redirecionar para get_yaml (que mostra YAML + pergunta sobre processamento IA)
                    logger.info(f"📄 Redirecionando para action='get_yaml' para sessão: {session_id}")
                    spec_stats = builder.builder.get_stats()
                    
                    _structured_responses_cache[session_id] = {
                        "response": "📄 **Especificação OpenAPI em YAML**",
                        "open_api": current_json,
                        "yaml_content": builder.builder.get_yaml(),
                        "action": "get_yaml",
                        "session_id": session_id,
                        "awaiting_integration_confirmation": True
                    }

                    return f"""📄 **Especificação OpenAPI em YAML:**

```yaml
{builder.builder.get_yaml()}
```

🎯 **Resumo da Especificação:**
- **Título:** {spec_stats.get('title', 'N/A')}
- **Versão:** {spec_stats.get('version', 'N/A')}
- **Endpoints:** {spec_stats.get('endpoints_count', 0)} paths
- **Schemas:** {spec_stats.get('schemas_count', 0)} componentes

💡 **Deseja processar esta especificação com IA e gerar a integração?**

Com o processamento IA, você terá:
✨ Detecção automática de autenticação
✨ Identificação de padrões de paginação
✨ Sugestão de chaves primárias
✨ YAML customizado salvo no Qdrant
✨ Integração disponível na aba "Connections"

**Responda "sim" para processar ou "não" para apenas visualizar.**"""

            # Para respostas intermediárias
            # Armazenar dados estruturados no cache
            _structured_responses_cache[session_id] = {
                "response": response,
                "next_question": builder.get_next_question(),
                "open_api": current_json,
                "action": "continue",
                "session_id": session_id
            }

            # ✅ NÃO adicionar JSON se já estiver presente na resposta (evita duplicação)
            if "```json" in response or "```yaml" in response:
                return response
            
            return f"""{response}

**📄 JSON OpenAPI Atual:**
```json
{builder.builder.get_json(indent=2)}
```"""
            
        elif action == "get_json":
            # ✅ MOSTRAR JSON E PERGUNTAR SE QUER PROCESSAR COM IA
            logger.info(f"📄 Exibindo JSON OpenAPI para sessão: {session_id}")
            
            current_json = builder.builder.get_spec()
            spec_stats = builder.builder.get_stats()
            
            # Armazenar dados estruturados no cache
            _structured_responses_cache[session_id] = {
                "response": "📄 **Especificação OpenAPI em JSON**",
                "open_api": current_json,
                "formatted_json": builder.builder.get_json(indent=2),
                "action": "get_json",
                "session_id": session_id,
                "awaiting_integration_confirmation": True  # Flag para indicar que está aguardando confirmação
            }

            return f"""📄 **Especificação OpenAPI em JSON:**

```json
{builder.builder.get_json(indent=2)}
```

🎯 **Resumo da Especificação:**
- **Título:** {spec_stats.get('title', 'N/A')}
- **Versão:** {spec_stats.get('version', 'N/A')}
- **Endpoints:** {spec_stats.get('endpoints_count', 0)} paths
- **Schemas:** {spec_stats.get('schemas_count', 0)} componentes

💡 **Deseja processar esta especificação com IA e gerar a integração?**

Com o processamento IA, você terá:
✨ Detecção automática de autenticação
✨ Identificação de padrões de paginação
✨ Sugestão de chaves primárias
✨ YAML customizado salvo no Qdrant
✨ Integração disponível na aba "Connections"

**Responda "sim" para processar ou "não" para apenas visualizar.**"""
            
        elif action == "get_yaml":
            # ✅ MOSTRAR YAML E PERGUNTAR SE QUER PROCESSAR COM IA
            logger.info(f"📄 Exibindo YAML OpenAPI para sessão: {session_id}")
            
            current_json = builder.builder.get_spec()
            spec_stats = builder.builder.get_stats()
            
            # Armazenar dados estruturados no cache
            _structured_responses_cache[session_id] = {
                "response": "📄 **Especificação OpenAPI em YAML**",
                "open_api": current_json,
                "yaml_content": builder.builder.get_yaml(),
                "action": "get_yaml",
                "session_id": session_id,
                "awaiting_integration_confirmation": True  # Flag para indicar que está aguardando confirmação
            }

            return f"""📄 **Especificação OpenAPI em YAML:**

```yaml
{builder.builder.get_yaml()}
```

🎯 **Resumo da Especificação:**
- **Título:** {spec_stats.get('title', 'N/A')}
- **Versão:** {spec_stats.get('version', 'N/A')}
- **Endpoints:** {spec_stats.get('endpoints_count', 0)} paths
- **Schemas:** {spec_stats.get('schemas_count', 0)} componentes

💡 **Deseja processar esta especificação com IA e gerar a integração?**

Com o processamento IA, você terá:
✨ Detecção automática de autenticação
✨ Identificação de padrões de paginação
✨ Sugestão de chaves primárias
✨ YAML customizado salvo no Qdrant
✨ Integração disponível na aba "Connections"

**Responda "sim" para processar ou "não" para apenas visualizar.**"""
            
        elif action == "integrate":
            # ✅ PROCESSAR COM IA E SALVAR NO QDRANT (quando usuário confirma)
            logger.info(f"🚀 Processando OpenAPI com IA para sessão: {session_id}")
            
            current_json = builder.builder.get_spec()
            spec_stats = builder.builder.get_stats()
            
            try:
                # Importar a ferramenta de integração
                from app.agent.tools.openapi_integration_tool import openapi_integration_tool
                from app.agent.core.context_vars import get_current_user_id
                import asyncio
                
                # Obter user_id do contexto
                user_id = get_current_user_id()
                
                logger.info(f"⚡ Iniciando processamento assíncrono para {spec_stats.get('title', 'N/A')}")
                
                # ⚡ PROCESSAMENTO RÁPIDO: Iniciar processamento em background
                # Criar task para processar em paralelo (fire-and-forget)
                asyncio.create_task(
                    openapi_integration_tool(
                        session_id=session_id,
                        openapi_json=current_json,
                        integration_name=None,
                        display_name=None,
                        categories=None
                    )
                )
                
                # ⚡ RETORNO IMEDIATO: Não aguardar o processamento completo
                logger.info(f"✅ Task de integração iniciada (user_id: {user_id})")
                
                # Armazenar dados estruturados no cache
                _structured_responses_cache[session_id] = {
                    "response": "✅ **Processamento Iniciado!**",
                    "open_api": current_json,
                    "processing": True,
                    "action": "integrate",
                    "session_id": session_id,
                    "stats": {
                        "title": spec_stats.get('title', 'N/A'),
                        "version": spec_stats.get('version', 'N/A'),
                        "endpoints_count": spec_stats.get('endpoints_count', 0),
                        "schemas_count": spec_stats.get('schemas_count', 0)
                    }
                }

                # ⚡ MENSAGEM CURTA E RÁPIDA
                return f"""✅ **Processamento Iniciado com Sucesso!**

🎯 **API:** {spec_stats.get('title', 'N/A')} v{spec_stats.get('version', 'N/A')}

⏳ **Status:** Processando com IA em background...
- ✨ Detectando autenticação
- ✨ Analisando endpoints
- ✨ Gerando YAML customizado
- ✨ Salvando no Qdrant

🎉 **Sua integração estará pronta em instantes!**

💡 **Próximos passos:**
- Acesse a aba **"Connections"** no dashboard
- Aguarde alguns segundos para o processamento concluir
- Sua integração aparecerá na seção "Conexões Geradas por IA"
- Clique em "Ativar Conexão" para usar"""

            except Exception as e:
                logger.error(f"❌ Erro ao processar com IA: {str(e)}")

                _structured_responses_cache[session_id] = {
                    "response": "❌ **Houve um problema ao salvar**",
                    "open_api": current_json,
                    "processed_with_ai": False,
                    "error": str(e),
                    "action": "integrate",
                    "session_id": session_id
                }

                return """❌ **Houve um problema ao salvar**

Por favor, tente novamente. Se o problema persistir, podemos recomeçar."""

        elif action == "get_spec":
            # Retornar spec para uso com outras ferramentas
            # Armazenar dados estruturados no cache
            _structured_responses_cache[session_id] = {
                "response": "📋 **Dados da especificação OpenAPI**",
                "spec": builder.get_current_spec(),
                "stats": builder.builder.get_stats(),
                "open_api": builder.builder.get_spec(),
                "action": "get_spec",
                "session_id": session_id
            }

            return f"""📋 **Dados da especificação OpenAPI**

**Título:** {builder.builder.get_stats()['title']}
**Versão:** {builder.builder.get_stats()['version']}
**Endpoints:** {builder.builder.get_stats()['endpoints_count']}
**Schemas:** {builder.builder.get_stats()['schemas_count']}

**JSON:**
```json
{builder.builder.get_json(indent=2)}
```"""
            
        else:
            # Armazenar dados estruturados no cache
            _structured_responses_cache[session_id] = {
                "response": "❌ Não entendi o que fazer. Pode me explicar melhor?",
                "valid_actions": ["start", "continue", "reset", "status", "get_json", "get_yaml", "integrate"],
                "error": f"Ação '{action}' não é suportada",
                "action": "error",
                "session_id": session_id
            }

            return "❌ Não entendi o que fazer. Pode me explicar melhor o que você precisa?"

    except Exception as e:
        logger.exception(f"❌ Erro na ferramenta conversacional: {str(e)}")

        # Armazenar dados estruturados no cache
        _structured_responses_cache[session_id] = {
            "response": "❌ **Ocorreu um erro.** Podemos recomeçar se preferir.",
            "error": str(e),
            "action": "error",
            "session_id": session_id
        }

        return "❌ **Ocorreu um erro.** Por favor, tente novamente. Podemos recomeçar se preferir."


# Criar ferramenta StructuredTool
ConversationalOpenAPITool = StructuredTool.from_function(
    func=conversational_openapi_tool,
    name="conversational_openapi",
    coroutine=conversational_openapi_tool,  # Função async
    description=    """
    Ferramenta conversacional para criar especificações OpenAPI através de diálogo interativo.
    
    **Como usar:**
    1. Inicie: action="start", session_id="minha_sessao"
    2. Continue: action="continue", user_input="resposta do usuário"
    3. Status: action="status" para ver progresso
    4. Reset: action="reset" para recomeçar
    5. Visualizar resultado: action="get_json" ou action="get_yaml"
    6. **NOVO:** Processar com IA: action="integrate" (quando usuário confirmar após ver JSON/YAML)
    
    **Fluxo:**
    - Coleta informações básicas (título, descrição, versão)
    - Define endpoints (método, path, parâmetros, respostas)
    - Cria schemas de dados
    - Configura segurança
    - Gera especificação OpenAPI completa
    
    **Fluxo de Integração (NOVO):**
    1. Usuário cria a API conversacionalmente
    2. Escolhe visualizar (action="get_json" ou "get_yaml")
    3. Sistema pergunta: "Deseja processar com IA?"
    4. Se usuário responder "sim": use action="integrate"
    5. Sistema processa com IA e salva no Qdrant
    6. Integração fica disponível na aba "Connections"
    
    **Ideal para:** Usuários que querem criar APIs do zero através de conversa natural.
    """,
    args_schema=ConversationalOpenAPIInput,
)


def get_session_builder(session_id: str) -> Optional[ConversationalOpenAPIBuilder]:
    """
    Retorna o builder de uma sessão específica.
    Tenta memória primeiro, depois disco (para sobreviver hot reloads).

    Args:
        session_id: ID da sessão

    Returns:
        Builder da sessão ou None se não existir
    """
    logger.info(f"🔍 BUSCANDO SESSÃO: {session_id}")

    # Tentar memória primeiro
    if session_id in _conversational_builders:
        logger.info(f"✅ Sessão {session_id} encontrada em MEMÓRIA")
        return _conversational_builders[session_id]

    # Tentar carregar do disco (sobrevive hot reload)
    logger.info(f"📂 Sessão {session_id} não em memória, tentando disco...")
    builder = _load_session_from_disk(session_id)
    if builder:
        _conversational_builders[session_id] = builder  # Cachear em memória
        logger.info(f"✅ Sessão {session_id} carregada do DISCO")
        return builder

    # Log detalhado sobre sessões disponíveis
    cache_path = _get_session_cache_path(session_id)
    logger.warning(f"❌ SESSÃO NÃO ENCONTRADA: {session_id}")
    logger.warning(f"   Caminho esperado: {cache_path}")
    logger.warning(f"   Arquivo existe: {os.path.exists(cache_path)}")

    # Listar sessões disponíveis
    try:
        available_sessions = [f.replace('.json', '') for f in os.listdir(_SESSION_CACHE_DIR) if f.endswith('.json')]
        logger.warning(f"   Sessões disponíveis: {available_sessions}")
    except Exception as e:
        logger.warning(f"   Erro ao listar sessões: {e}")

    return None


def get_or_create_session_builder(session_id: str) -> ConversationalOpenAPIBuilder:
    """
    Retorna o builder de uma sessão ou cria uma nova.
    Tenta memória, depois disco, depois cria nova.

    Args:
        session_id: ID da sessão

    Returns:
        Builder da sessão (existente ou nova)
    """
    # Tentar obter existente (memória ou disco)
    builder = get_session_builder(session_id)
    if builder:
        return builder

    # Criar nova
    _conversational_builders[session_id] = ConversationalOpenAPIBuilder()
    logger.info(f"📝 Nova sessão criada: {session_id}")
    return _conversational_builders[session_id]


def save_session_builder(session_id: str, builder: ConversationalOpenAPIBuilder) -> None:
    """
    Salva/atualiza um builder em uma sessão (memória + disco).

    Args:
        session_id: ID da sessão
        builder: Builder a salvar
    """
    _conversational_builders[session_id] = builder
    _save_session_to_disk(session_id, builder)  # Persistir em disco
    logger.debug(f"💾 Sessão salva: {session_id}")


def cleanup_session(session_id: str) -> bool:
    """
    Remove uma sessão da memória.
    
    Args:
        session_id: ID da sessão
        
    Returns:
        True se removida, False se não existia
    """
    if session_id in _conversational_builders:
        del _conversational_builders[session_id]
        logger.info(f"🗑️ Sessão removida: {session_id}")
        return True
    return False




def _sync_with_session_context(session_id: str, builder: ConversationalOpenAPIBuilder) -> None:
    """
    Sincroniza o builder com o estado salvo no SessionContext.
    
    Args:
        session_id: ID da sessão
        builder: Builder conversacional
    """
    try:
        from app.agent.core.session_manager import get_session_context
        
        session_context = get_session_context(session_id, create_if_not_exists=False)
        if session_context and session_context.openapi_builder_state:
            # Restaurar estado do builder
            state = session_context.openapi_builder_state
            
            # Restaurar especificação OpenAPI
            if "spec" in state:
                builder.builder.spec = state["spec"]
            
            # Restaurar progresso da conversa
            if "current_step" in state:
                builder.current_step = state["current_step"]
            if "collected_data" in state:
                builder.collected_data = state["collected_data"]
            if "current_endpoint_data" in state:
                builder.current_endpoint_data = state["current_endpoint_data"]
                
            logger.info(f"🔄 Estado do OpenAPI Builder restaurado para sessão {session_id}")
            
    except Exception as e:
        logger.warning(f"⚠️ Erro ao sincronizar com SessionContext: {str(e)}")


def _save_to_session_context(session_id: str, builder: ConversationalOpenAPIBuilder) -> None:
    """
    Salva o estado atual do builder no SessionContext.
    
    Args:
        session_id: ID da sessão
        builder: Builder conversacional
    """
    try:
        from app.agent.core.session_manager import get_session_context
        
        session_context = get_session_context(session_id, create_if_not_exists=True)
        if session_context:
            # Salvar estado completo
            session_context.openapi_builder_state = {
                "spec": builder.builder.spec,
                "current_step": builder.current_step,
                "collected_data": builder.collected_data,
                "current_endpoint_data": builder.current_endpoint_data,
                "stats": builder.builder.get_stats()
            }
            
            # Atualizar metadados da sessão
            session_context.metadata["has_openapi_builder"] = True
            session_context.metadata["openapi_title"] = builder.builder.spec.get("info", {}).get("title", "")
            session_context.metadata["openapi_endpoints_count"] = len(builder.builder.spec.get("paths", {}))
            
            logger.debug(f"💾 Estado do OpenAPI Builder salvo para sessão {session_id}")
            
    except Exception as e:
        logger.warning(f"⚠️ Erro ao salvar no SessionContext: {str(e)}")


def _clear_session_openapi_state(session_id: str) -> None:
    """
    Limpa o estado do OpenAPI Builder no SessionContext.

    Args:
        session_id: ID da sessão
    """
    try:
        from app.agent.core.session_manager import get_session_context

        session_context = get_session_context(session_id, create_if_not_exists=False)
        if session_context:
            session_context.openapi_builder_state = None
            session_context.metadata.pop("has_openapi_builder", None)
            session_context.metadata.pop("openapi_title", None)
            session_context.metadata.pop("openapi_endpoints_count", None)

            logger.info(f"🧹 Estado do OpenAPI Builder limpo para sessão {session_id}")

    except Exception as e:
        logger.warning(f"⚠️ Erro ao limpar SessionContext: {str(e)}")


def get_structured_response(session_id: str) -> Optional[dict]:
    """
    Obtém a resposta estruturada mais recente de uma sessão.

    Args:
        session_id: ID da sessão

    Returns:
        Dados estruturados ou None se não existir
    """
    return _structured_responses_cache.get(session_id)


def clear_structured_response_cache(session_id: Optional[str] = None) -> None:
    """
    Limpa o cache de respostas estruturadas.

    Args:
        session_id: ID específico da sessão ou None para limpar tudo
    """
    if session_id:
        _structured_responses_cache.pop(session_id, None)
        logger.debug(f"🧹 Cache de respostas estruturadas limpo para sessão {session_id}")
    else:
        _structured_responses_cache.clear()
        logger.info(f"🧹 Cache de respostas estruturadas completamente limpo")


def remove_conversational_builder_session(session_id: str) -> bool:
    """
    Remove uma sessão do builder conversacional e do cache.

    Args:
        session_id: ID da sessão

    Returns:
        True se removida, False se não existia
    """
    removed = False
    if session_id in _conversational_builders:
        del _conversational_builders[session_id]
        removed = True
        logger.info(f"🗑️ Builder conversacional removido: {session_id}")
    
    if session_id in _structured_responses_cache:
        del _structured_responses_cache[session_id]
        logger.info(f"🗑️ Cache de resposta estruturada removido: {session_id}")
    
    return removed


def list_active_sessions() -> Dict[str, Dict[str, Any]]:
    """
    Lista todas as sessões ativas com builders conversacionais.

    Returns:
        Dicionário com informações das sessões
    """
    sessions = {}
    for session_id, builder in _conversational_builders.items():
        sessions[session_id] = {
            "progress": builder.get_progress(),
            "stats": builder.builder.get_stats(),
            "has_cached_response": session_id in _structured_responses_cache
        }
    return sessions
