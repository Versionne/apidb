"""
LangGraph Pipeline

Pipeline stateful usando LangGraph para orquestração avançada do agente.
"""
import logging
from typing import Dict, Any, Optional, List, TypedDict
from datetime import datetime

from langgraph.graph import StateGraph, START, END  # type: ignore

from app.agent.handlers import ConversationHandler, MCPHandler, ErrorHandler, LoggingHandler
from app.agent.tools import get_mcp_tools
from app.agent.core.agent import Agent
from app.agent.config import agent_config

logger = logging.getLogger(__name__)


class PipelineResult:
    """Resultado da execução da pipeline."""
    def __init__(self, success: bool, response: str, error: Optional[str] = None, metadata: Optional[Dict[str, Any]] = None, structured_data: Optional[Dict[str, Any]] = None):
        self.success = success
        self.response = response
        self.error = error
        self.metadata = metadata or {}
        self.structured_data = structured_data  # Dados estruturados da ferramenta


class ValidationResult:
    """Resultado da validação."""
    def __init__(self, valid: bool, error_message: Optional[str] = None):
        self.is_valid = valid
        self.error_message = error_message


class AgentState(TypedDict):
    """Estado completo do agente no grafo."""
    # Input
    message: str
    context: Dict[str, Any]
    session_id: Optional[str]  # Novo: ID da sessão

    # Processing
    validation_result: Optional[ValidationResult]
    built_context: Optional[Dict[str, Any]]
    agent_response: Optional[str]
    tool_calls: List[Dict[str, Any]]

    # Output
    final_response: Optional[str]
    error: Optional[str]

    # Metadata
    memory_updated: bool
    execution_time: Optional[float]
    start_time: Optional[datetime]


class GraphPipeline:
    """
    Pipeline baseada em LangGraph.

    Implementa o fluxo stateful conforme o diagrama:
    InputValidation → ContextBuilding → AgentExecution → ToolCheck
    → (MCPExecution | MemoryUpdate) → ResponseFormatting
    """

    def __init__(self):
        self.conversation_handler = ConversationHandler()
        self.mcp_handler = MCPHandler()
        self.error_handler = ErrorHandler()
        self.logging_handler = LoggingHandler()

        # Criar grafo
        self.graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        """Constrói o grafo de execução."""
        # Criar grafo
        workflow = StateGraph(AgentState)

        # Adicionar nós
        workflow.add_node("input_validation", self._input_validation_node)
        workflow.add_node("context_building", self._context_building_node)
        workflow.add_node("agent_execution", self._agent_execution_node)
        workflow.add_node("tool_check", self._tool_check_node)
        workflow.add_node("mcp_execution", self._mcp_execution_node)
        workflow.add_node("memory_update", self._memory_update_node)
        workflow.add_node("response_formatting", self._response_formatting_node)
        workflow.add_node("error_handling", self._error_handling_node)

        # Definir fluxo principal
        workflow.add_edge(START, "input_validation")

        # Validação → Context ou Error
        workflow.add_conditional_edges(
            "input_validation",
            self._should_build_context,
            {
                "build_context": "context_building",
                "handle_error": "error_handling"
            }
        )

        # Fluxo principal
        workflow.add_edge("context_building", "agent_execution")
        workflow.add_edge("agent_execution", "tool_check")

        # Tool Check → MCP ou Memory
        workflow.add_conditional_edges(
            "tool_check",
            self._should_execute_tools,
            {
                "execute_tools": "mcp_execution",
                "update_memory": "memory_update"
            }
        )

        # Fluxo final
        workflow.add_edge("mcp_execution", "memory_update")
        workflow.add_edge("memory_update", "response_formatting")
        workflow.add_edge("error_handling", "response_formatting")
        workflow.add_edge("response_formatting", END)

        # Compilar grafo com recursion_limit aumentado para evitar erro
        # Limite padrão é 25, aumentamos para 50 para conversas mais longas
        return workflow.compile(
            checkpointer=None,
            interrupt_before=None,
            interrupt_after=None,
            debug=False
        )

    # ========== NÓS DO GRAFO ==========

    async def _input_validation_node(self, state: AgentState) -> AgentState:
        """Nó: Validação de entrada."""
        await self.logging_handler.log_operation("input_validation", {"step": "start"})

        try:
            validation = await self.conversation_handler.validate(state["message"])

            await self.logging_handler.log_operation(
                "input_validation",
                {"valid": validation.is_valid, "step": "complete"}
            )

            return {
                **state,
                "validation_result": validation,
                "start_time": datetime.now()
            }

        except Exception as e:
            await self.logging_handler.log_operation(
                "input_validation",
                {"error": str(e), "step": "error"}
            )
            raise

    async def _context_building_node(self, state: AgentState) -> AgentState:
        """Nó: Construção de contexto."""
        await self.logging_handler.log_operation("context_building", {"step": "start"})

        try:
            # Passar session_id para o handler
            built_context = await self.conversation_handler.build_context(
                state["message"], 
                session_id=state.get("session_id")
            )

            # Combinar com contexto existente
            combined_context = {**state["context"], **built_context}

            await self.logging_handler.log_operation(
                "context_building",
                {"context_keys": list(combined_context.keys()), "step": "complete"}
            )

            return {
                **state,
                "built_context": combined_context
            }

        except Exception as e:
            await self.logging_handler.log_operation(
                "context_building",
                {"error": str(e), "step": "error"}
            )
            raise

    async def _agent_execution_node(self, state: AgentState) -> AgentState:
        """Nó: Execução do agente LangChain."""
        await self.logging_handler.log_operation("agent_execution", {"step": "start"})

        try:
            # Inicializar agente se necessário
            agent = Agent()

            # Executar
            response = await agent.execute(state["message"], state["built_context"])

            # ✅ Extrair texto para log se a resposta for um dicionário
            response_text = response.get("text", str(response)) if isinstance(response, dict) else response
            
            await self.logging_handler.log_operation(
                "agent_execution",
                {"response_length": len(response_text), "step": "complete"}
            )

            return {
                **state,
                "agent_response": response
            }

        except Exception as e:
            await self.logging_handler.log_operation(
                "agent_execution",
                {"error": str(e), "step": "error"}
            )
            raise

    async def _tool_check_node(self, state: AgentState) -> AgentState:
        """Nó: Verificação de tool calls."""
        await self.logging_handler.log_operation("tool_check", {"step": "start"})

        try:
            # Por enquanto, não detectar tool calls automaticamente
            # Futuramente implementar parsing real de tool calls do LangChain
            tool_calls = []

            await self.logging_handler.log_operation(
                "tool_check",
                {"has_tools": False, "tool_count": 0, "step": "complete"}
            )

            return {
                **state,
                "tool_calls": tool_calls
            }

        except Exception as e:
            await self.logging_handler.log_operation(
                "tool_check",
                {"error": str(e), "step": "error"}
            )
            raise

    async def _mcp_execution_node(self, state: AgentState) -> AgentState:
        """Nó: Execução de ferramentas MCP."""
        await self.logging_handler.log_operation("mcp_execution", {"step": "start"})

        try:
            tool_results = []

            for tool_call in state["tool_calls"]:
                result = await self.mcp_handler.execute_tool(
                    tool_call["name"],
                    tool_call["args"]
                )
                tool_results.append(result)

            # Combinar resultados (por enquanto, último resultado)
            combined_result = tool_results[-1] if tool_results else state["agent_response"]

            await self.logging_handler.log_operation(
                "mcp_execution",
                {"tool_results": len(tool_results), "step": "complete"}
            )

            return {
                **state,
                "agent_response": combined_result
            }

        except Exception as e:
            await self.logging_handler.log_operation(
                "mcp_execution",
                {"error": str(e), "step": "error"}
            )
            raise

    async def _memory_update_node(self, state: AgentState) -> AgentState:
        """Nó: Atualização de memória."""
        await self.logging_handler.log_operation("memory_update", {"step": "start"})

        try:
            # ✅ Extrair texto se a resposta for um dicionário estruturado
            response_for_memory = state["final_response"] or state["agent_response"]
            if isinstance(response_for_memory, dict):
                # Se for dicionário, extrair o campo "text"
                response_for_memory = response_for_memory.get("text", str(response_for_memory))
            
            await self.conversation_handler.update_memory(
                state["message"],
                response_for_memory,
                session_id=state.get("session_id")  # Passar session_id
            )

            await self.logging_handler.log_operation("memory_update", {"step": "complete"})

            return {
                **state,
                "memory_updated": True
            }

        except Exception as e:
            await self.logging_handler.log_operation(
                "memory_update",
                {"error": str(e), "step": "error"}
            )
            raise

    async def _response_formatting_node(self, state: AgentState) -> AgentState:
        """Nó: Formatação final da resposta."""
        await self.logging_handler.log_operation("response_formatting", {"step": "start"})

        try:
            # Calcular tempo de execução
            execution_time = None
            if state["start_time"]:
                execution_time = (datetime.now() - state["start_time"]).total_seconds()

            # Preparar resposta final
            if state["error"]:
                final_response = f"❌ {state['error']}"
            else:
                final_response = state["agent_response"]

            await self.logging_handler.log_performance(
                "pipeline_complete",
                state["start_time"].timestamp() if state["start_time"] else 0,
                {"response_length": len(final_response or "")}
            )

            return {
                **state,
                "final_response": final_response,
                "execution_time": execution_time
            }

        except Exception as e:
            await self.logging_handler.log_operation(
                "response_formatting",
                {"error": str(e), "step": "error"}
            )
            raise

    async def _error_handling_node(self, state: AgentState) -> AgentState:
        """Nó: Tratamento de erros."""
        await self.logging_handler.log_operation("error_handling", {"step": "start"})

        try:
            error_message = "Erro interno do sistema"

            if state["validation_result"] and not state["validation_result"].is_valid:
                error_message = state["validation_result"].error_message or "Entrada inválida"

            # Tratamento adicional se necessário
            friendly_error = await self.error_handler.handle(
                Exception(error_message),
                {"message": state["message"]}
            )

            await self.logging_handler.log_operation(
                "error_handling",
                {"error": error_message, "step": "complete"}
            )

            return {
                **state,
                "error": friendly_error
            }

        except Exception as e:
            await self.logging_handler.log_operation(
                "error_handling",
                {"error": str(e), "step": "error"}
            )
            return {
                **state,
                "error": "Erro crítico no sistema"
            }

    # ========== FUNÇÕES CONDICIONAIS ==========

    def _should_build_context(self, state: AgentState) -> str:
        """Decide se deve construir contexto ou tratar erro."""
        if state["validation_result"] and state["validation_result"].is_valid:
            return "build_context"
        return "handle_error"

    def _should_execute_tools(self, state: AgentState) -> str:
        """Decide se deve executar tools ou atualizar memória."""
        if state["tool_calls"]:
            return "execute_tools"
        return "update_memory"

    # ========== INTERFACE PÚBLICA ==========

    async def execute(
        self, 
        message: str, 
        context: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Executa a pipeline completa.

        Args:
            message: Mensagem do usuário
            context: Contexto adicional
            session_id: ID da sessão (opcional)

        Returns:
            Resultado da execução
        """
        # Estado inicial
        initial_state = AgentState(
            message=message,
            context=context or {},
            session_id=session_id,  # Novo: incluir session_id
            validation_result=None,
            built_context=None,
            agent_response=None,
            tool_calls=[],
            final_response=None,
            error=None,
            memory_updated=False,
            execution_time=None,
            start_time=None
        )

        # Executar grafo com recursion_limit aumentado para 100
        config = {"recursion_limit": 100}
        final_state = await self.graph.ainvoke(initial_state, config=config)

        # Verificar se há dados estruturados na resposta
        structured_data = None
        response_text = ""
        
        if final_state["agent_response"] and isinstance(final_state["agent_response"], dict):
            if "text" in final_state["agent_response"] and "structured_data" in final_state["agent_response"]:
                # Resposta do agent com dados estruturados separados
                response_text = final_state["agent_response"]["text"]
                structured_data = final_state["agent_response"]["structured_data"]
            else:
                # Resposta estruturada direta (fallback)
                structured_data = final_state["agent_response"]
                response_text = ""
        else:
            response_text = final_state["final_response"] or final_state["agent_response"] or ""

        return PipelineResult(
            success=not bool(final_state["error"]),
            response=response_text,
            error=final_state["error"],
            metadata={
                "execution_time": final_state["execution_time"],
                "tool_calls": len(final_state["tool_calls"]),
                "memory_updated": final_state["memory_updated"]
            },
            structured_data=structured_data
        )

    async def clear_memory(self, session_id: Optional[str] = None):
        """
        Limpa a memória da conversa.
        
        Args:
            session_id: ID da sessão específica (opcional)
        """
        await self.conversation_handler.clear_memory(session_id)
        await self.logging_handler.log_operation("memory_cleared", {"session_id": session_id})

    def get_stats(self) -> Dict[str, Any]:
        """Retorna estatísticas consolidadas."""
        return {
            "conversation": self.conversation_handler.get_stats(),
            "mcp": self.mcp_handler.get_stats(),
            "logging": self.logging_handler.get_stats(),
            "config": agent_config.model_dump(),
            "graph_nodes": len(self.graph.get_graph().nodes)
        }

    def visualize_graph(self) -> str:
        """Retorna representação Mermaid do grafo."""
        return self.graph.get_graph().draw_mermaid()
