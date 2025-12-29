"""
Agent Core

Lógica principal simplificada do agente LangChain.
"""
import json
import logging
from pathlib import Path
from typing import Any, Optional

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

from app.agent.tools.mcp_tools import get_mcp_tools
from app.agent.config import agent_config
from app.configs.settings import llm_settings
from app.utils.prompt_loader import PromptLoader

logger = logging.getLogger(__name__)

# Logger específico para debug de chat conversacional
chat_logger = logging.getLogger("chat_debug")


class Agent:
    """
    Agente LangChain simplificado.

    Foca apenas no essencial: executar prompts e usar ferramentas.
    """

    def __init__(self):
        self.llm = None
        self.agent_graph = None
        self.conversation_memory: list[BaseMessage] = []

        self._initialize()

    def _initialize(self):
        """Inicializa componentes do agente."""
        try:
            logger.info("🚀 Inicializando Agent Core...")

            self._initialize_llm()
            self._create_agent_graph()

            logger.info("✅ Agent Core inicializado")

        except Exception as e:
            logger.exception(f"❌ Erro na inicialização do Agent: {str(e)}")
            raise

    def _initialize_llm(self):
        """Inicializa o LLM baseado nas configurações."""
        provider = str(llm_settings.llm_provider).lower()

        if provider == "openai":
            self.llm = ChatOpenAI(
                model=llm_settings.openai_model,
                temperature=agent_config.temperature,
                max_tokens=agent_config.max_tokens,
                api_key=llm_settings.openai_api_key
            )
            logger.info(f"🔧 LLM inicializado: OpenAI - {llm_settings.openai_model}")
            
        elif provider == "litellm":
            # LiteLLM é compatível com LangChain via ChatOpenAI
            # LangChain automaticamente usa as env vars (GEMINI_API_KEY, OPENAI_API_KEY, etc)
            
            # Configurar model baseado no primário
            primary_model = llm_settings.litellm_primary_model
            
            # Se usar proxy LiteLLM, apontar base_url para ele
            if llm_settings.litellm_api_base:
                self.llm = ChatOpenAI(
                    model=primary_model,
                    temperature=agent_config.temperature,
                    max_tokens=agent_config.max_tokens,
                    base_url=llm_settings.litellm_api_base,
                    api_key="anything"  # Proxy não requer key
                )
                logger.info(f"🔧 LLM inicializado: LiteLLM Proxy - {primary_model}")
            else:
                # Sem proxy: LiteLLM usa env vars automaticamente
                # Nota: LangChain não tem integração direta com LiteLLM,
                # mas LiteLLM funciona como drop-in replacement via env vars
                
                # Configurar env vars para LiteLLM
                import os
                if llm_settings.gemini_api_key:
                    os.environ["GEMINI_API_KEY"] = llm_settings.gemini_api_key
                if llm_settings.geminipro_api_key and not os.environ.get("GEMINI_API_KEY"):
                    os.environ["GEMINI_API_KEY"] = llm_settings.geminipro_api_key
                if llm_settings.openai_api_key:
                    os.environ["OPENAI_API_KEY"] = llm_settings.openai_api_key
                
                # Usar ChatOpenAI com modelo LiteLLM
                # LiteLLM vai interceptar automaticamente
                self.llm = ChatOpenAI(
                    model=primary_model,
                    temperature=agent_config.temperature,
                    max_tokens=agent_config.max_tokens,
                )
                
                logger.info(f"🔧 LLM inicializado: LiteLLM - {primary_model}")
                
                # Log fallbacks configurados
                fallback_models = []
                if llm_settings.gemini_model and llm_settings.gemini_api_key:
                    fallback_models.append(f"gemini/{llm_settings.gemini_model}")
                if llm_settings.openai_model and llm_settings.openai_api_key:
                    fallback_models.append(f"openai/{llm_settings.openai_model}")
                if llm_settings.geminipro_model and llm_settings.geminipro_api_key:
                    fallback_models.append(f"gemini/{llm_settings.geminipro_model}")
                
                # Remover primário dos fallbacks
                fallback_models = [m for m in fallback_models if m != primary_model]
                
                if fallback_models:
                    logger.info(f"   Fallbacks disponíveis: {', '.join(fallback_models)}")
        else:
            raise ValueError(f"Provider LLM não suportado: {provider}")

        logger.info(f"✅ Agent LLM pronto para uso")

    def _create_agent_graph(self):
        """Cria o grafo do agente usando LangGraph."""
        # Obter ferramentas
        tools = get_mcp_tools()

        # Carregar system prompt do arquivo
        prompts_dir = Path(__file__).parent.parent / "prompts"
        prompt_loader = PromptLoader(prompts_dir=prompts_dir)
        system_prompt = prompt_loader.load("conversational_openapi_prompt")

        logger.info("📄 System prompt carregado de: conversational_openapi_prompt.md")

        # Criar o agente usando LangGraph
        self.agent_graph = create_react_agent(
            model=self.llm,
            tools=tools,
            prompt=system_prompt
        )

        logger.info("🔧 Agent Graph criado com LangGraph")

    async def execute(self, message: str, context: dict[str, Any]) -> str:
        """
        Executa uma mensagem através do agente.

        Args:
            message: Mensagem do usuário
            context: Contexto da conversa

        Returns:
            Resposta do agente
        """
        try:
            session_id = context.get("session_id", "unknown")
            
            # ==================== LOG: INÍCIO DA EXECUÇÃO ====================
            chat_logger.info("=" * 80)
            chat_logger.info(f"🚀 [EXECUTE] Nova execução - Session: {session_id}")
            chat_logger.info(f"📝 [USER_INPUT] Mensagem do usuário: {message[:200]}{'...' if len(message) > 200 else ''}")
            chat_logger.info("=" * 80)
            
            # ==================== BYPASS LLM SE HÁ SESSÃO OPENAPI ATIVA ====================
            # Detecta se existe sessão conversacional ativa e chama ferramenta diretamente
            # Isso evita que o LLM responda diretamente sem chamar a ferramenta
            bypass_result = await self._try_bypass_llm_for_active_session(session_id, message)
            if bypass_result is not None:
                chat_logger.info(f"✅ [BYPASS] Sessão OpenAPI ativa - ferramenta chamada diretamente")
                
                # Atualizar memória
                if agent_config.memory_enabled:
                    self._update_memory(message, bypass_result.get("text", str(bypass_result)))
                
                return bypass_result
            
            # Preparar mensagens com histórico
            messages = self._format_chat_history(context)
            messages.append(HumanMessage(content=message))
            
            chat_logger.info(f"📚 [HISTORY] Histórico formatado: {len(messages)} mensagens")

            # ==================== LOG: CHAMADA DA LLM ====================
            chat_logger.info(f"🤖 [LLM_CALL] Invocando LLM via LangGraph...")
            
            # Executar o grafo
            response = await self.agent_graph.ainvoke({"messages": messages})
            
            # ==================== LOG: ANÁLISE DAS MENSAGENS DE RESPOSTA ====================
            if "messages" in response:
                chat_logger.info(f"📨 [RESPONSE] Total de mensagens na resposta: {len(response['messages'])}")
                
                for idx, msg in enumerate(response["messages"]):
                    msg_type = type(msg).__name__
                    
                    # Log detalhado para cada tipo de mensagem
                    if hasattr(msg, "tool_calls") and msg.tool_calls:
                        # AIMessage com tool_calls
                        for tool_call in msg.tool_calls:
                            tool_name = tool_call.get("name", "unknown")
                            tool_args = tool_call.get("args", {})
                            
                            # ==================== LOG: TOOL CALL COM ACTION ====================
                            action_value = tool_args.get("action", "N/A")
                            user_input_value = tool_args.get("user_input", "N/A")
                            session_id_value = tool_args.get("session_id", "N/A")
                            
                            chat_logger.info("-" * 60)
                            chat_logger.info(f"🔧 [TOOL_CALL] Msg #{idx} - Tool: {tool_name}")
                            chat_logger.info(f"   ➡️  ACTION: {action_value}")
                            chat_logger.info(f"   ➡️  USER_INPUT: {user_input_value[:100] if user_input_value != 'N/A' else 'N/A'}{'...' if user_input_value != 'N/A' and len(str(user_input_value)) > 100 else ''}")
                            chat_logger.info(f"   ➡️  SESSION_ID: {session_id_value}")
                            chat_logger.info(f"   📋 ARGS COMPLETOS: {json.dumps(tool_args, ensure_ascii=False, default=str)[:500]}")
                            chat_logger.info("-" * 60)
                            
                    elif isinstance(msg, ToolMessage):
                        # ToolMessage (resultado da ferramenta)
                        content_preview = str(msg.content)[:300] if msg.content else "vazio"
                        chat_logger.info(f"📤 [TOOL_RESULT] Msg #{idx} - Tool ID: {getattr(msg, 'tool_call_id', 'N/A')}")
                        chat_logger.info(f"   📄 Conteúdo: {content_preview}...")
                        
                    elif isinstance(msg, AIMessage):
                        content_preview = str(msg.content)[:200] if msg.content else "vazio"
                        chat_logger.info(f"🤖 [AI_MSG] Msg #{idx} - Conteúdo: {content_preview}...")
                        
                    elif isinstance(msg, HumanMessage):
                        content_preview = str(msg.content)[:100] if msg.content else "vazio"
                        chat_logger.info(f"👤 [HUMAN_MSG] Msg #{idx} - Conteúdo: {content_preview}...")
                    else:
                        chat_logger.info(f"❓ [OTHER_MSG] Msg #{idx} - Tipo: {msg_type}")

            # Extrair resposta (a última mensagem do agente)
            if "messages" in response and len(response["messages"]) > 0:
                last_message = response["messages"][-1]
                final_answer = last_message.content if hasattr(last_message, "content") else str(last_message)
            else:
                final_answer = "Não foi possível gerar uma resposta"

            # ==================== LOG: RESPOSTA FINAL ====================
            chat_logger.info("=" * 80)
            chat_logger.info(f"✅ [FINAL_ANSWER] Resposta final (primeiros 300 chars):")
            chat_logger.info(f"   {final_answer[:300]}{'...' if len(str(final_answer)) > 300 else ''}")
            chat_logger.info("=" * 80)

            # Verificar se há dados estruturados no cache para esta sessão
            structured_data = None

            # Tentar obter dados estruturados do cache da ferramenta conversacional
            try:
                from app.agent.tools.conversational_openapi_tool import get_structured_response

                # Se a resposta contém referência à ferramenta conversacional, buscar dados estruturados
                if "conversational_openapi" in str(final_answer).lower() or "open_api" in str(final_answer).lower():
                    # Extrair session_id do contexto
                    ctx_session_id = context.get("session_id")
                    if ctx_session_id:
                        structured_data = get_structured_response(ctx_session_id)
                        if structured_data:
                            cached_action = structured_data.get("action", "N/A")
                            chat_logger.info(f"📦 [STRUCTURED_DATA] Dados estruturados encontrados - Action no cache: {cached_action}")
            except Exception as e:
                logger.warning(f"⚠️ Erro ao buscar dados estruturados: {str(e)}")

            # Atualizar memória
            if agent_config.memory_enabled:
                self._update_memory(message, final_answer)

            # Retornar resposta com dados estruturados se disponíveis
            if structured_data:
                return {
                    "text": final_answer,
                    "structured_data": structured_data
                }
            else:
                return final_answer

        except Exception as e:
            logger.exception(f"Erro na execução do agente: {str(e)}")
            chat_logger.error(f"❌ [ERROR] Erro na execução: {str(e)}")
            raise

    async def _try_bypass_llm_for_active_session(
        self, 
        session_id: str, 
        message: str
    ) -> Optional[dict]:
        """
        Verifica se há sessão OpenAPI ativa e chama ferramenta diretamente.
        
        Isso evita que o LLM responda diretamente sem chamar a ferramenta,
        garantindo que cada resposta do usuário seja processada corretamente
        pelo builder conversacional.
        
        Args:
            session_id: ID da sessão
            message: Mensagem do usuário
            
        Returns:
            Resposta estruturada se bypassou, None caso contrário
        """
        try:
            from app.agent.tools.conversational_openapi_tool import (
                get_session_builder,
                conversational_openapi_tool,
                get_structured_response
            )
            
            # Verificar se há sessão ativa para este session_id
            builder = get_session_builder(session_id)
            
            if builder is None:
                chat_logger.info(f"🔍 [BYPASS_CHECK] Nenhuma sessão OpenAPI ativa para: {session_id}")
                return None
            
            # Há sessão ativa! Vamos processar diretamente
            current_step = builder.current_step
            # Verificar se está na etapa de finalização
            is_in_finalization = current_step == "finalization"
            
            chat_logger.info(f"⚡ [BYPASS] Sessão OpenAPI ativa detectada!")
            chat_logger.info(f"   📍 Step atual: {current_step}")
            chat_logger.info(f"   🏁 Em finalização: {is_in_finalization}")
            chat_logger.info(f"   📝 Input do usuário: {message[:100]}...")
            
            # Se a especificação está na etapa de finalização, deixar LLM decidir
            # (o usuário pode querer ver JSON, YAML, etc.)
            if is_in_finalization:
                chat_logger.info(f"✅ [BYPASS] Em finalização - deixando LLM processar opções")
                return None
            
            # Chamar ferramenta diretamente com action="continue"
            chat_logger.info(f"🔧 [BYPASS] Chamando conversational_openapi diretamente...")
            
            tool_result = await conversational_openapi_tool(
                session_id=session_id,
                user_input=message,
                action="continue"
            )
            
            chat_logger.info(f"✅ [BYPASS] Ferramenta retornou: {str(tool_result)[:200]}...")
            
            # Buscar dados estruturados
            structured_data = get_structured_response(session_id)
            
            if structured_data:
                chat_logger.info(f"📦 [BYPASS] Dados estruturados obtidos - Action: {structured_data.get('action', 'N/A')}")
                return {
                    "text": tool_result,
                    "structured_data": structured_data
                }
            else:
                return {
                    "text": tool_result,
                    "structured_data": None
                }
                
        except Exception as e:
            chat_logger.error(f"❌ [BYPASS_ERROR] Erro ao tentar bypass: {str(e)}")
            logger.exception(f"Erro no bypass de sessão OpenAPI: {str(e)}")
            # Em caso de erro, deixar LLM processar normalmente
            return None

    def _format_chat_history(self, context: dict[str, Any]) -> list[BaseMessage]:
        """
        Formata histórico da conversa para LangChain.

        Args:
            context: Contexto da conversa

        Returns:
            Lista de mensagens formatadas
        """
        if not agent_config.memory_enabled:
            return []

        # Usar histórico do context se disponível
        history = context.get("history", [])

        formatted_history = []
        for msg in history[-10:]:  # Últimas 10 mensagens
            if msg["role"] == "user":
                formatted_history.append(HumanMessage(content=msg["content"]))
            elif msg["role"] == "assistant":
                formatted_history.append(AIMessage(content=msg["content"]))

        return formatted_history

    def _format_structured_response(self, structured_response: dict) -> str:
        """
        Formatar resposta estruturada para exibição.

        Args:
            structured_response: Resposta estruturada da ferramenta

        Returns:
            String formatada para o usuário
        """
        try:
            # Extrair campos principais
            response_text = structured_response.get("response", "")

            # Construir resposta formatada
            formatted_parts = []

            # Adicionar texto principal
            if response_text:
                formatted_parts.append(response_text)

            # Adicionar próxima pergunta se existir
            next_question = structured_response.get("next_question")
            if next_question:
                formatted_parts.append(f"\n\n{next_question}")

            # Adicionar progresso se existir
            progress = structured_response.get("progress")
            if progress:
                formatted_parts.append(f"\n\n📊 **Progresso:** {progress.get('percentage', 0):.1f}%")
                formatted_parts.append(f"**Etapa Atual:** {progress.get('current_step', 'N/A')}")

            # Adicionar estatísticas se existir
            stats = structured_response.get("stats")
            if stats:
                formatted_parts.append("\n**Estatísticas:**")
                formatted_parts.append(f"- Título: {stats.get('title', 'N/A')}")
                formatted_parts.append(f"- Endpoints: {stats.get('endpoints_count', 0)}")
                formatted_parts.append(f"- Schemas: {stats.get('schemas_count', 0)}")

            # Adicionar próximos passos se existir
            next_steps = structured_response.get("next_steps")
            if next_steps:
                formatted_parts.append("\n**Próximos passos:**")
                for step in next_steps:
                    formatted_parts.append(f"- {step}")

            # Adicionar status se existir
            status = structured_response.get("status")
            if status == "completed":
                formatted_parts.append("\n🎉 **Especificação OpenAPI concluída!**")

            # Retornar resposta formatada sem JSON (será adicionado separadamente)
            return "\n".join(formatted_parts)

        except Exception as e:
            logger.exception(f"Erro ao formatar resposta estruturada: {str(e)}")
            return str(structured_response)

    def _update_memory(self, user_message: str, assistant_response: str):
        """
        Atualiza memória interna do agente.

        Args:
            user_message: Mensagem do usuário
            assistant_response: Resposta do assistente
        """
        self.conversation_memory.append(HumanMessage(content=user_message))
        self.conversation_memory.append(AIMessage(content=assistant_response))

        # Manter limite
        if len(self.conversation_memory) > agent_config.max_history_length:
            self.conversation_memory = self.conversation_memory[-agent_config.max_history_length:]

    def clear_memory(self):
        """Limpa memória do agente."""
        self.conversation_memory.clear()
        logger.info("Memória do agente limpa")

    def get_stats(self) -> dict[str, Any]:
        """
        Retorna estatísticas do agente.

        Returns:
            Estatísticas básicas
        """
        return {
            "memory_size": len(self.conversation_memory),
            "llm_provider": str(llm_settings.llm_provider),
            "llm_model": getattr(llm_settings, f"{str(llm_settings.llm_provider).lower()}_model", "unknown")
        }
