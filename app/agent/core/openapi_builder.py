"""
OpenAPI Builder - Construção Dinâmica de Especificações OpenAPI

Sistema para construir especificações OpenAPI através de conversação interativa.
"""
import logging
from typing import Dict, Any, List, Optional, Union
from datetime import datetime
from pydantic import BaseModel, Field
from enum import Enum

logger = logging.getLogger(__name__)


class OpenAPIVersion(str, Enum):
    """Versões suportadas do OpenAPI."""
    V3_0_0 = "3.0.0"
    V3_0_1 = "3.0.1"
    V3_1_0 = "3.1.0"


class HTTPMethod(str, Enum):
    """Métodos HTTP suportados."""
    GET = "get"
    POST = "post"
    PUT = "put"
    PATCH = "patch"
    DELETE = "delete"
    HEAD = "head"
    OPTIONS = "options"


class ParameterLocation(str, Enum):
    """Localização dos parâmetros."""
    QUERY = "query"
    PATH = "path"
    HEADER = "header"
    COOKIE = "cookie"


class SchemaType(str, Enum):
    """Tipos de schema suportados."""
    STRING = "string"
    INTEGER = "integer"
    NUMBER = "number"
    BOOLEAN = "boolean"
    ARRAY = "array"
    OBJECT = "object"


class OpenAPIParameter(BaseModel):
    """Modelo para parâmetros OpenAPI."""
    name: str
    location: ParameterLocation = Field(alias="in")
    description: Optional[str] = None
    required: bool = False
    schema_type: SchemaType = Field(alias="type", default=SchemaType.STRING)
    example: Optional[Any] = None


class OpenAPIResponse(BaseModel):
    """Modelo para respostas OpenAPI."""
    status_code: str
    description: str
    content_type: str = "application/json"
    schema_ref: Optional[str] = None
    example: Optional[Dict[str, Any]] = None


class OpenAPIEndpoint(BaseModel):
    """Modelo para endpoints OpenAPI."""
    path: str
    method: HTTPMethod
    summary: Optional[str] = None
    description: Optional[str] = None
    parameters: List[OpenAPIParameter] = []
    responses: List[OpenAPIResponse] = []
    tags: List[str] = []
    operation_id: Optional[str] = None


class OpenAPISchema(BaseModel):
    """Modelo para schemas de componentes."""
    name: str
    type: SchemaType = SchemaType.OBJECT
    properties: Dict[str, Dict[str, Any]] = {}
    required: List[str] = []
    description: Optional[str] = None
    example: Optional[Dict[str, Any]] = None


class OpenAPIBuilder:
    """
    Construtor dinâmico de especificações OpenAPI.
    
    Permite construir especificações OpenAPI através de conversação,
    adicionando endpoints, schemas e configurações incrementalmente.
    """

    def __init__(self):
        """Inicializa o builder com estrutura básica."""
        self.spec: Dict[str, Any] = {
            "openapi": OpenAPIVersion.V3_0_0.value,
            "info": {
                "title": "API em Construção",
                "version": "1.0.0",
                "description": "API criada através de conversação interativa"
            },
            "servers": [],
            "paths": {},
            "components": {
                "schemas": {},
                "securitySchemes": {}
            },
            "security": [],
            "tags": []
        }
        self.endpoints: List[OpenAPIEndpoint] = []
        self.schemas: List[OpenAPISchema] = []
        self.creation_timestamp = datetime.now()

    def set_basic_info(
        self,
        title: str,
        version: str = "1.0.0",
        description: Optional[str] = None,
        base_url: Optional[str] = None
    ) -> "OpenAPIBuilder":
        """
        Define informações básicas da API.
        
        Args:
            title: Título da API
            version: Versão da API
            description: Descrição da API
            base_url: URL base da API
            
        Returns:
            Self para chaining
        """
        self.spec["info"]["title"] = title
        self.spec["info"]["version"] = version
        
        if description:
            self.spec["info"]["description"] = description
            
        if base_url:
            self.spec["servers"] = [{"url": base_url}]
            
        logger.info(f"📝 Info básica definida: {title} v{version}")
        return self

    def add_endpoint(self, endpoint: OpenAPIEndpoint) -> "OpenAPIBuilder":
        """
        Adiciona um endpoint à especificação.
        
        Args:
            endpoint: Endpoint a ser adicionado
            
        Returns:
            Self para chaining
        """
        # Adicionar à lista interna
        self.endpoints.append(endpoint)
        
        # Construir path no spec
        if endpoint.path not in self.spec["paths"]:
            self.spec["paths"][endpoint.path] = {}
            
        # Construir operação
        # ✅ Garantir que method é convertido corretamente (enum → string)
        method_str = endpoint.method.value if hasattr(endpoint.method, 'value') else str(endpoint.method)
        operation = {
            "summary": endpoint.summary or f"{method_str.upper()} {endpoint.path}",
            "description": endpoint.description,
            "responses": {}
        }
        logger.info(f"📝 Endpoint adicionado: {method_str.upper()} {endpoint.path} - Summary: {endpoint.summary}")
        
        # Adicionar parâmetros
        if endpoint.parameters:
            operation["parameters"] = []
            for param in endpoint.parameters:
                operation["parameters"].append({
                    "name": param.name,
                    "in": param.location.value,
                    "description": param.description,
                    "required": param.required,
                    "schema": {"type": param.schema_type.value}
                })
                
        # Adicionar respostas
        for response in endpoint.responses:
            operation["responses"][response.status_code] = {
                "description": response.description
            }
            
            if response.schema_ref:
                operation["responses"][response.status_code]["content"] = {
                    response.content_type: {
                        "schema": {"$ref": f"#/components/schemas/{response.schema_ref}"}
                    }
                }
                
        # Adicionar tags
        if endpoint.tags:
            operation["tags"] = endpoint.tags
            
        # Adicionar operationId
        if endpoint.operation_id:
            operation["operationId"] = endpoint.operation_id
            
        self.spec["paths"][endpoint.path][endpoint.method.value] = operation
        
        logger.info(f"🔗 Endpoint adicionado: {endpoint.method.upper()} {endpoint.path}")
        return self

    def add_schema(self, schema: OpenAPISchema) -> "OpenAPIBuilder":
        """
        Adiciona um schema de componente.
        
        Args:
            schema: Schema a ser adicionado
            
        Returns:
            Self para chaining
        """
        self.schemas.append(schema)
        
        # Construir schema no spec
        schema_def = {
            "type": schema.type.value,
            "description": schema.description
        }
        
        if schema.type == SchemaType.OBJECT:
            schema_def["properties"] = schema.properties
            if schema.required:
                schema_def["required"] = schema.required
                
        if schema.example:
            schema_def["example"] = schema.example
            
        self.spec["components"]["schemas"][schema.name] = schema_def
        
        logger.info(f"📋 Schema adicionado: {schema.name}")
        return self

    def add_security_scheme(
        self,
        name: str,
        scheme_type: str,
        **kwargs
    ) -> "OpenAPIBuilder":
        """
        Adiciona esquema de segurança.
        
        Args:
            name: Nome do esquema
            scheme_type: Tipo (apiKey, http, oauth2, openIdConnect)
            **kwargs: Parâmetros específicos do tipo
            
        Returns:
            Self para chaining
        """
        security_scheme = {"type": scheme_type, **kwargs}
        self.spec["components"]["securitySchemes"][name] = security_scheme
        
        # ✅ APLICAR SEGURANÇA GLOBALMENTE
        self.spec["security"] = [{name: []}]
        logger.info(f"🔐 Esquema de segurança '{name}' adicionado e aplicado globalmente")
        
        return self

    def add_tag(self, name: str, description: Optional[str] = None) -> "OpenAPIBuilder":
        """
        Adiciona uma tag.
        
        Args:
            name: Nome da tag
            description: Descrição da tag
            
        Returns:
            Self para chaining
        """
        tag = {"name": name}
        if description:
            tag["description"] = description
            
        self.spec["tags"].append(tag)
        
        logger.info(f"🏷️ Tag adicionada: {name}")
        return self

    def get_spec(self) -> Dict[str, Any]:
        """
        Retorna a especificação OpenAPI completa.
        
        Returns:
            Especificação OpenAPI como dicionário
        """
        return self.spec.copy()

    def get_json(self, indent: int = 2) -> str:
        """
        Retorna a especificação como JSON formatado.
        
        Args:
            indent: Indentação do JSON
            
        Returns:
            JSON formatado
        """
        import json
        return json.dumps(self.spec, indent=indent, ensure_ascii=False)

    def get_yaml(self) -> str:
        """
        Retorna a especificação como YAML.
        
        Returns:
            YAML formatado
        """
        import yaml
        return yaml.dump(self.spec, default_flow_style=False, allow_unicode=True)

    def get_stats(self) -> Dict[str, Any]:
        """
        Retorna estatísticas da especificação.
        
        Returns:
            Estatísticas da construção
        """
        return {
            "title": self.spec["info"]["title"],
            "version": self.spec["info"]["version"],
            "endpoints_count": len(self.endpoints),
            "schemas_count": len(self.schemas),
            "paths_count": len(self.spec["paths"]),
            "tags_count": len(self.spec["tags"]),
            "security_schemes_count": len(self.spec["components"]["securitySchemes"]),
            "creation_timestamp": self.creation_timestamp.isoformat(),
            "openapi_version": self.spec["openapi"]
        }

    def validate(self) -> List[str]:
        """
        Valida a especificação atual.
        
        Returns:
            Lista de erros/avisos de validação
        """
        issues = []
        
        # Validações básicas
        if not self.spec["info"]["title"].strip():
            issues.append("Título da API não pode estar vazio")
            
        if not self.spec["paths"]:
            issues.append("API deve ter pelo menos um endpoint")
            
        # Validar endpoints
        for path, methods in self.spec["paths"].items():
            if not methods:
                issues.append(f"Path '{path}' não tem métodos definidos")
                
            for method, operation in methods.items():
                if not operation.get("responses"):
                    issues.append(f"Endpoint {method.upper()} {path} não tem respostas definidas")
                    
        return issues

    def reset(self) -> "OpenAPIBuilder":
        """
        Reseta o builder para estado inicial.
        
        Returns:
            Self para chaining
        """
        self.__init__()
        logger.info("🔄 Builder resetado")
        return self


class ConversationalOpenAPIBuilder:
    """
    Builder conversacional que guia o usuário através de perguntas
    para construir uma especificação OpenAPI completa.
    """
    
    def __init__(self):
        """Inicializa o builder conversacional."""
        self.builder = OpenAPIBuilder()
        self.current_step = "basic_info"
        self.collected_data: Dict[str, Any] = {}
        self.conversation_flow = [
            "basic_info",
            "endpoints",
            "schemas", 
            "security",
            "finalization"
        ]
        self.current_endpoint_data: Dict[str, Any] = {}
        self.current_schema_data: Dict[str, Any] = {}  # ✅ Para schemas conversacionais
        
    def get_next_question(self) -> str:
        """
        Retorna a próxima pergunta baseada no estado atual.
        
        Returns:
            Pergunta para o usuário
        """
        if self.current_step == "basic_info":
            return self._get_basic_info_question()
        elif self.current_step == "endpoints":
            return self._get_endpoints_question()
        elif self.current_step == "schemas":
            return self._get_schemas_question()
        elif self.current_step == "security":
            return self._get_security_question()
        elif self.current_step == "finalization":
            return self._get_finalization_question()
        else:
            return "Especificação OpenAPI concluída! 🎉"
            
    def process_answer(self, answer: str) -> str:
        """
        Processa a resposta do usuário e atualiza o estado.
        
        Args:
            answer: Resposta do usuário
            
        Returns:
            Feedback ou próxima pergunta
        """
        try:
            if self.current_step == "basic_info":
                return self._process_basic_info(answer)
            elif self.current_step == "endpoints":
                return self._process_endpoints(answer)
            elif self.current_step == "schemas":
                return self._process_schemas(answer)
            elif self.current_step == "security":
                return self._process_security(answer)
            elif self.current_step == "finalization":
                return self._process_finalization(answer)
            else:
                return "Processo concluído!"
                
        except Exception as e:
            logger.exception(f"Erro ao processar resposta: {str(e)}")
            return f"❌ Erro ao processar resposta: {str(e)}. Tente novamente."
    
    def _get_basic_info_question(self) -> str:
        """Retorna pergunta sobre informações básicas."""
        if "title" not in self.collected_data:
            return "📝 **Vamos criar sua API OpenAPI!**\n\nQual é o **título** da sua API? (ex: 'API de Usuários', 'E-commerce API')"
        elif "description" not in self.collected_data:
            return f"📋 Ótimo! Sua API se chamará **{self.collected_data['title']}**.\n\nAgora, me dê uma **descrição** da API (o que ela faz?):"
        elif "version" not in self.collected_data:
            return "🔢 Qual é a **versão** da API? (ex: '1.0.0', '2.1.0'):"
        elif "base_url" not in self.collected_data:
            return "🌐 Qual é a **URL base** da API? (ex: 'https://api.exemplo.com', 'http://localhost:3000'):"
        else:
            return self._advance_to_next_step()
    
    def _get_endpoints_question(self) -> str:
        """Retorna pergunta sobre endpoints."""
        if not hasattr(self, '_endpoints_started'):
            self._endpoints_started = True
            return "🔗 **Agora vamos definir os endpoints da sua API!**\n\nMe diga o **primeiro endpoint**. Formato: `MÉTODO /caminho` ou `MÉTODO /caminho - descrição` (ex: 'GET /usuarios', 'POST /produtos - Cria um novo produto').\n\nDigite 'concluir' para pular esta etapa:"
        
        if "path" not in self.current_endpoint_data:
            return "🔗 Me diga o **próximo endpoint** (formato: `MÉTODO /caminho`) ou digite 'concluir' para finalizar os endpoints:"
        elif "summary" not in self.current_endpoint_data:
            method_upper = self.current_endpoint_data['method'].value.upper() if hasattr(self.current_endpoint_data['method'], 'value') else str(self.current_endpoint_data['method']).upper()
            return f"📝 Endpoint **{method_upper} {self.current_endpoint_data['path']}** registrado!\n\nQual é o **resumo/descrição** deste endpoint? (o que ele faz?):"
        elif "parameters" not in self.current_endpoint_data:
            return "📋 Este endpoint precisa de **parâmetros**? Se sim, liste-os (ex: 'id:path, nome:query, limit:query'). Se não, digite 'não':"
        elif "responses" not in self.current_endpoint_data:
            return "📤 Quais **códigos de resposta** este endpoint retorna? (ex: '200:Sucesso, 404:Não encontrado'):"
        else:
            return self._finalize_current_endpoint()
    
    def _get_schemas_question(self) -> str:
        """Retorna pergunta sobre schemas - fluxo conversacional."""
        # ✅ Se estamos no meio da criação de um schema
        if self.current_schema_data:
            if "name" in self.current_schema_data and "description" not in self.current_schema_data:
                return f"📝 Qual é a **descrição** do schema **{self.current_schema_data['name']}**? (ou digite 'pular' para usar descrição padrão):"
            
            elif "description" in self.current_schema_data and "properties" not in self.current_schema_data:
                return f"🔧 Quais são as **propriedades/campos** do schema **{self.current_schema_data['name']}**?\n\nFormato: `nome:tipo` separados por vírgula\nExemplo: `id:integer, nome:string, email:string, ativo:boolean`\n\nTipos válidos: string, integer, number, boolean, array, object"
            
            elif "properties" in self.current_schema_data and "required" not in self.current_schema_data:
                props = list(self.current_schema_data.get("properties", {}).keys())
                if props:
                    return f"⚠️ Quais campos são **obrigatórios**? (separados por vírgula)\n\nCampos disponíveis: {', '.join(props)}\n\nDigite os nomes ou 'nenhum':"
                else:
                    return self._finalize_current_schema()
            
            else:
                return self._finalize_current_schema()
        
        # ✅ Início ou próximo schema
        if not hasattr(self, '_schemas_started'):
            self._schemas_started = True
            return "📋 **Vamos definir os schemas (modelos de dados)!**\n\nSchemas são estruturas que representam os dados da sua API (ex: Usuario, Produto, Pedido).\n\nQual é o **nome do primeiro schema**? (ou digite 'pular' se não precisar):"
        
        return "📋 **Próximo schema** ou digite 'concluir' para finalizar:"
    
    def _get_security_question(self) -> str:
        """Retorna pergunta sobre segurança."""
        # ✅ Sempre retornar a pergunta de segurança
        # O avanço para próximo step acontece DEPOIS de processar a resposta
        return "🔐 **Configuração de Segurança**\n\nSua API usa autenticação? Escolha:\n1. **API Key**\n2. **Bearer Token**\n3. **OAuth2**\n4. **Nenhuma**\n\nDigite o número:"
    
    def _get_finalization_question(self) -> str:
        """Retorna pergunta de finalização."""
        return "🎉 **Especificação OpenAPI criada com sucesso!**\n\nDeseja:\n1. **Ver o JSON**\n2. **Ver o YAML**\n3. **Ver estatísticas**\n4. **Finalizar**\n\nDigite o número:"
    
    def _is_url(self, text: str) -> bool:
        """Verifica se o texto é uma URL."""
        text = text.strip().lower()
        return text.startswith("http://") or text.startswith("https://")
    
    def _is_endpoint(self, text: str) -> bool:
        """Verifica se o texto parece ser um endpoint (MÉTODO /caminho)."""
        text = text.strip().upper()
        http_methods = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]
        for method in http_methods:
            if text.startswith(method + " /") or text.startswith(method + "/"):
                return True
        return False
    
    def _get_default_response_description(self, code: str) -> str:
        """Retorna descrição padrão para um código HTTP."""
        defaults = {
            "200": "Sucesso",
            "201": "Criado com sucesso",
            "204": "Sem conteúdo",
            "400": "Requisição inválida",
            "401": "Não autorizado",
            "403": "Acesso negado",
            "404": "Não encontrado",
            "409": "Conflito",
            "422": "Entidade não processável",
            "500": "Erro interno do servidor",
            "502": "Bad Gateway",
            "503": "Serviço indisponível"
        }
        return defaults.get(code, "Resposta")
    
    def _extract_url(self, text: str) -> str:
        """Extrai URL de um texto (pode conter 'A URL base é ...')."""
        import re
        # Tentar extrair URL do texto
        url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'
        match = re.search(url_pattern, text)
        if match:
            return match.group(0)
        return text.strip()
    
    def _process_basic_info(self, answer: str) -> str:
        """Processa informações básicas."""
        answer_stripped = answer.strip()
        
        # ✅ Se receber endpoint enquanto esperando URL, pular URL e ir para endpoints
        if self._is_endpoint(answer_stripped) and "base_url" not in self.collected_data:
            logger.info(f"🔗 Endpoint detectado enquanto esperava URL: {answer_stripped}")
            # Preencher campos faltantes com defaults
            if "title" not in self.collected_data:
                self.collected_data["title"] = "API em Construção"
            if "description" not in self.collected_data:
                self.collected_data["description"] = "API criada através de conversação interativa"
            if "version" not in self.collected_data:
                self.collected_data["version"] = "1.0.0"
            self.collected_data["base_url"] = None  # URL será definida depois se necessário
            
            # Aplicar informações básicas ao builder
            self.builder.set_basic_info(
                title=self.collected_data["title"],
                version=self.collected_data["version"],
                description=self.collected_data["description"],
                base_url=self.collected_data["base_url"]
            )
            # Avançar para endpoints e processar o endpoint recebido
            self.current_step = "endpoints"
            return self._process_endpoints(answer_stripped)
        
        # ✅ Detectar URL mesmo quando esperando outros campos
        # Se receber URL e base_url ainda não foi definido, salvar como base_url
        if self._is_url(answer_stripped) or "http://" in answer_stripped or "https://" in answer_stripped:
            url = self._extract_url(answer_stripped)
            if "base_url" not in self.collected_data and url:
                logger.info(f"🌐 URL detectada automaticamente: {url}")
                self.collected_data["base_url"] = url
                # Se ainda faltam outros campos, preencher com defaults
                if "title" not in self.collected_data:
                    self.collected_data["title"] = "API em Construção"
                if "description" not in self.collected_data:
                    self.collected_data["description"] = "API criada através de conversação interativa"
                if "version" not in self.collected_data:
                    self.collected_data["version"] = "1.0.0"
                # Aplicar informações básicas ao builder
                self.builder.set_basic_info(
                    title=self.collected_data["title"],
                    version=self.collected_data["version"],
                    description=self.collected_data["description"],
                    base_url=self.collected_data["base_url"]
                )
                return self._advance_to_next_step()
        
        if "title" not in self.collected_data:
            self.collected_data["title"] = answer_stripped
            # ✅ Atualizar spec imediatamente
            self.builder.spec["info"]["title"] = answer_stripped
            logger.info(f"📝 Título definido: {answer_stripped}")
            return self.get_next_question()
        elif "description" not in self.collected_data:
            self.collected_data["description"] = answer_stripped
            # ✅ Atualizar spec imediatamente
            self.builder.spec["info"]["description"] = answer_stripped
            logger.info(f"📝 Descrição definida: {answer_stripped}")
            return self.get_next_question()
        elif "version" not in self.collected_data:
            self.collected_data["version"] = answer_stripped or "1.0.0"
            # ✅ Atualizar spec imediatamente
            self.builder.spec["info"]["version"] = answer_stripped or "1.0.0"
            logger.info(f"📝 Versão definida: {answer_stripped or '1.0.0'}")
            return self.get_next_question()
        elif "base_url" not in self.collected_data:
            # ✅ Se parecer endpoint, pular URL e processar como endpoint
            if self._is_endpoint(answer_stripped):
                logger.info(f"🔗 Endpoint detectado ao invés de URL: {answer_stripped}")
                self.collected_data["base_url"] = None
                self.builder.set_basic_info(
                    title=self.collected_data["title"],
                    version=self.collected_data["version"],
                    description=self.collected_data["description"],
                    base_url=None
                )
                self.current_step = "endpoints"
                return self._process_endpoints(answer_stripped)
            
            # Extrair URL se contiver texto extra
            url = self._extract_url(answer_stripped) if answer_stripped else None
            self.collected_data["base_url"] = url
            # ✅ Atualizar spec imediatamente
            if url:
                if not self.builder.spec.get("servers"):
                    self.builder.spec["servers"] = []
                if len(self.builder.spec["servers"]) == 0:
                    self.builder.spec["servers"].append({"url": url})
                else:
                    self.builder.spec["servers"][0]["url"] = url
                logger.info(f"🌐 URL base definida: {url}")
            # Aplicar informações básicas ao builder
            self.builder.set_basic_info(
                title=self.collected_data["title"],
                version=self.collected_data["version"],
                description=self.collected_data["description"],
                base_url=self.collected_data["base_url"]
            )
            return self._advance_to_next_step()
    
    def _process_endpoints(self, answer: str) -> str:
        """Processa endpoints."""
        answer = answer.strip()
        answer_lower = answer.lower()
        
        # ✅ Se estamos esperando um NOVO endpoint (path não definido), verificar se quer finalizar
        if "path" not in self.current_endpoint_data:
            # Reconhecer múltiplas variações de "concluir/finalizar"
            finish_keywords = ["concluir", "finalizar", "pronto", "fim", "terminar", "done", "finish", "skip"]
            # "não" só finaliza se estiver sozinho ou com contexto de finalização
            negative_finish = answer_lower in ["não", "nao", "n", "no"] or "não quero" in answer_lower or "nao quero" in answer_lower
            
            if any(keyword in answer_lower for keyword in finish_keywords) or negative_finish:
                logger.info(f"🔚 Usuário solicitou finalizar endpoints com: '{answer}'")
                return self._advance_to_next_step()
        
        if "path" not in self.current_endpoint_data:
            # Parsear método e path
            try:
                # ✅ Melhorar parsing: "GET /tasks - descrição" ou "GET /tasks"
                # Primeiro, extrair método
                parts = answer.split(" ", 1)
                if len(parts) < 2:
                    return "❌ Formato inválido. Use: `MÉTODO /caminho` (ex: 'GET /usuarios')"
                
                method = parts[0].upper()
                rest = parts[1].strip()
                
                if method not in ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]:
                    return "❌ Método inválido. Use: GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS"
                
                # ✅ Extrair path e descrição separadamente
                # Formatos suportados:
                # - "GET /tasks" -> path="/tasks", summary=None
                # - "GET /tasks - Lista tarefas" -> path="/tasks", summary="Lista tarefas"
                # - "GET /tasks Lista tarefas" -> path="/tasks", summary="Lista tarefas"
                
                path = rest
                summary = None
                
                # Verificar se tem " - " como separador de descrição
                if " - " in rest:
                    path_part, desc_part = rest.split(" - ", 1)
                    path = path_part.strip()
                    summary = desc_part.strip()
                # Verificar se path tem espaço após o caminho (indica descrição)
                elif " " in rest and rest.startswith("/"):
                    # Encontrar onde termina o path (primeiro espaço após /)
                    space_idx = rest.find(" ", 1)
                    if space_idx > 0:
                        path = rest[:space_idx].strip()
                        summary = rest[space_idx:].strip()
                
                # Garantir que path começa com /
                if not path.startswith("/"):
                    path = "/" + path
                
                logger.info(f"📝 Endpoint parseado: method={method}, path={path}, summary={summary}")
                
                self.current_endpoint_data = {
                    "method": HTTPMethod(method.lower()),
                    "path": path
                }
                
                # Se já temos summary, adicionar
                if summary:
                    self.current_endpoint_data["summary"] = summary
                
                return self.get_next_question()
                
            except Exception as e:
                logger.exception(f"Erro ao parsear endpoint: {str(e)}")
                return f"❌ Erro ao processar endpoint: {str(e)}. Tente novamente."
        
        elif "summary" not in self.current_endpoint_data:
            # ✅ "não" ou "pular" significa sem descrição/summary
            if answer_lower in ["não", "nao", "no", "n", "pular", "skip", "none", "nenhum"]:
                self.current_endpoint_data["summary"] = None
                logger.info(f"📝 Summary pulado para endpoint")
            else:
                self.current_endpoint_data["summary"] = answer
            return self.get_next_question()
        
        elif "parameters" not in self.current_endpoint_data:
            if answer_lower in ["não", "nao", "no", "n", "nenhum", "none", "skip"]:
                self.current_endpoint_data["parameters"] = []
            else:
                # Parsear parâmetros: "id:path, nome:query"
                params = []
                for param_str in answer.split(","):
                    param_str = param_str.strip()
                    if ":" in param_str:
                        name, location = param_str.split(":", 1)
                        location_clean = location.strip().lower()
                        # Validar location
                        if location_clean not in ["path", "query", "header", "cookie"]:
                            location_clean = "query"  # Default para query
                        params.append(OpenAPIParameter(**{
                            "name": name.strip(),
                            "in": location_clean,
                            "required": location_clean == "path"
                        }))
                self.current_endpoint_data["parameters"] = params
            return self.get_next_question()
        
        elif "responses" not in self.current_endpoint_data:
            # ✅ Parsear respostas com suporte a múltiplos formatos:
            # - "200:Sucesso, 404:Não encontrado" (formato com descrição)
            # - "200 - Sucesso, 404 - Erro" (formato com hífen)
            # - "200 Sucesso, 404 Erro" (formato com espaço)
            # - "200 e 404" ou "200, 404" (apenas códigos, sem descrição)
            # - "200" (código único)
            responses = []
            
            # ✅ Normalizar separadores: "e" vira ","
            normalized = answer.replace(" e ", ",").replace(" E ", ",")
            
            for resp_str in normalized.split(","):
                resp_str = resp_str.strip()
                if not resp_str:
                    continue
                    
                code = None
                desc = None
                
                # Formato "200:Sucesso"
                if ":" in resp_str:
                    parts = resp_str.split(":", 1)
                    code = parts[0].strip()
                    desc = parts[1].strip() if len(parts) > 1 else None
                # Formato "200 - Sucesso"
                elif " - " in resp_str:
                    parts = resp_str.split(" - ", 1)
                    code = parts[0].strip()
                    desc = parts[1].strip() if len(parts) > 1 else None
                # Formato "200 Sucesso" ou apenas "200"
                elif resp_str and resp_str[0].isdigit():
                    parts = resp_str.split(" ", 1)
                    code = parts[0].strip()
                    # Se a segunda parte NÃO começa com dígito, é descrição
                    if len(parts) > 1 and not parts[1].strip()[0].isdigit():
                        desc = parts[1].strip()
                
                # ✅ Validar que code é numérico e adicionar
                if code and code.isdigit():
                    # Se não tem descrição, usar default baseado no código
                    if not desc:
                        desc = self._get_default_response_description(code)
                    responses.append(OpenAPIResponse(
                        status_code=code,
                        description=desc
                    ))
                    logger.info(f"📤 Resposta parseada: {code} - {desc}")
            
            # Se não conseguiu parsear nenhuma resposta, usar default
            if not responses:
                responses = [OpenAPIResponse(status_code="200", description="Sucesso")]
                logger.warning(f"⚠️ Não foi possível parsear respostas de '{answer}', usando default 200")
            
            self.current_endpoint_data["responses"] = responses
            return self._finalize_current_endpoint()
    
    def _process_schemas(self, answer: str) -> str:
        """Processa schemas de forma conversacional."""
        answer_lower = answer.lower().strip()
        answer_stripped = answer.strip()
        
        # ✅ Reconhecer variações de skip/finalizar APENAS se não estamos no meio de um schema
        skip_keywords = ["pular", "concluir", "skip", "não", "nao", "no", "none", "nenhum", "finalizar", "fim"]
        
        # Se estamos no início (sem schema em construção) e usuário quer pular
        if not self.current_schema_data and (answer_lower in skip_keywords):
            logger.info(f"🔚 Usuário solicitou pular schemas com: '{answer}'")
            return self._advance_to_next_step()
        
        # ✅ FLUXO CONVERSACIONAL DE SCHEMA
        
        # 1. Nome do schema
        if "name" not in self.current_schema_data:
            # Verificar se quer finalizar após adicionar schemas
            if answer_lower in ["concluir", "finalizar", "fim"] and hasattr(self, '_schemas_started'):
                logger.info(f"🔚 Usuário finalizou schemas")
                return self._advance_to_next_step()
            
            self.current_schema_data["name"] = answer_stripped
            logger.info(f"📋 Schema iniciado: {answer_stripped}")
            return self.get_next_question()
        
        # 2. Descrição do schema
        elif "description" not in self.current_schema_data:
            if answer_lower in ["pular", "skip", "não", "nao", "n"]:
                self.current_schema_data["description"] = f"Schema para {self.current_schema_data['name']}"
            else:
                self.current_schema_data["description"] = answer_stripped
            logger.info(f"📝 Descrição do schema: {self.current_schema_data['description']}")
            return self.get_next_question()
        
        # 3. Propriedades do schema
        elif "properties" not in self.current_schema_data:
            if answer_lower in ["pular", "skip", "não", "nao", "n", "nenhum"]:
                self.current_schema_data["properties"] = {}
                self.current_schema_data["required"] = []
                return self._finalize_current_schema()
            
            # Parsear propriedades: "id:integer, nome:string, email:string"
            properties = {}
            type_mapping = {
                "string": "string",
                "str": "string",
                "texto": "string",
                "integer": "integer",
                "int": "integer",
                "numero": "integer",
                "inteiro": "integer",
                "number": "number",
                "float": "number",
                "decimal": "number",
                "boolean": "boolean",
                "bool": "boolean",
                "booleano": "boolean",
                "array": "array",
                "lista": "array",
                "object": "object",
                "objeto": "object"
            }
            
            for prop_str in answer.split(","):
                prop_str = prop_str.strip()
                if ":" in prop_str:
                    name, prop_type = prop_str.split(":", 1)
                    name = name.strip()
                    prop_type = prop_type.strip().lower()
                    mapped_type = type_mapping.get(prop_type, "string")
                    properties[name] = {"type": mapped_type}
                    logger.info(f"   📌 Propriedade: {name} ({mapped_type})")
                elif prop_str:
                    # Se não tem tipo, assume string
                    properties[prop_str] = {"type": "string"}
                    logger.info(f"   📌 Propriedade: {prop_str} (string - default)")
            
            self.current_schema_data["properties"] = properties
            logger.info(f"🔧 Total de propriedades: {len(properties)}")
            
            if not properties:
                self.current_schema_data["required"] = []
                return self._finalize_current_schema()
            
            return self.get_next_question()
        
        # 4. Campos obrigatórios
        elif "required" not in self.current_schema_data:
            if answer_lower in ["nenhum", "não", "nao", "n", "no", "none", "pular", "skip"]:
                self.current_schema_data["required"] = []
            else:
                # Parsear campos obrigatórios
                required = [r.strip() for r in answer.split(",") if r.strip()]
                # Validar que os campos existem nas propriedades
                valid_required = [r for r in required if r in self.current_schema_data.get("properties", {})]
                self.current_schema_data["required"] = valid_required
                logger.info(f"⚠️ Campos obrigatórios: {valid_required}")
            
            return self._finalize_current_schema()
        
        return self.get_next_question()
    
    def _finalize_current_schema(self) -> str:
        """Finaliza o schema atual e adiciona ao builder."""
        if not self.current_schema_data or "name" not in self.current_schema_data:
            return self.get_next_question()
        
        logger.info(f"🔧 Finalizando schema: {self.current_schema_data}")
        
        schema = OpenAPISchema(
            name=self.current_schema_data.get("name", "Schema"),
            type=SchemaType.OBJECT,
            properties=self.current_schema_data.get("properties", {}),
            required=self.current_schema_data.get("required", []),
            description=self.current_schema_data.get("description", "")
        )
        
        self.builder.add_schema(schema)
        logger.info(f"✅ Schema '{schema.name}' adicionado com {len(schema.properties)} propriedades")
        
        # Limpar para próximo schema
        self.current_schema_data = {}
        
        return f"✅ Schema **{schema.name}** adicionado com sucesso!\n\n" + self.get_next_question()
    
    def _process_security(self, answer: str) -> str:
        """Processa configuração de segurança."""
        answer_clean = answer.strip()
        answer_lower = answer_clean.lower()
        logger.info(f"🔐 Processando segurança com resposta: '{answer}'")
        
        # ✅ Mapear respostas por texto também
        if answer_clean == "1" or "api key" in answer_lower or "apikey" in answer_lower:
            logger.info("🔑 Adicionando API Key auth...")
            self.builder.spec["components"]["securitySchemes"]["ApiKeyAuth"] = {
                "type": "apiKey",
                "in": "header",
                "name": "X-API-Key"
            }
            self.builder.spec["security"] = [{"ApiKeyAuth": []}]
            logger.info(f"🔐 Esquema de segurança adicionado: ApiKeyAuth (apiKey)")
            return "✅ **API Key** configurado!\n\n" + self._advance_to_next_step()
        
        elif answer_clean == "2" or "bearer" in answer_lower or "jwt" in answer_lower or "token" in answer_lower:
            logger.info("🎫 Adicionando Bearer Token auth...")
            self.builder.spec["components"]["securitySchemes"]["BearerAuth"] = {
                "type": "http",
                "scheme": "bearer",
                "bearerFormat": "JWT"
            }
            self.builder.spec["security"] = [{"BearerAuth": []}]
            logger.info(f"🔐 Esquema de segurança adicionado: BearerAuth (http)")
            return "✅ **Bearer Token** configurado!\n\n" + self._advance_to_next_step()
        
        elif answer_clean == "3" or "oauth" in answer_lower:
            logger.info("🔐 Adicionando OAuth2 auth...")
            self.builder.spec["components"]["securitySchemes"]["OAuth2"] = {
                "type": "oauth2",
                "flows": {}
            }
            self.builder.spec["security"] = [{"OAuth2": []}]
            logger.info(f"🔐 Esquema de segurança adicionado: OAuth2 (oauth2)")
            return "✅ **OAuth2** configurado!\n\n" + self._advance_to_next_step()
        
        elif answer_clean == "4" or answer_lower in ["não", "nao", "no", "n", "nenhuma", "nenhum", "none", "pular", "skip"]:
            logger.info("❌ Sem autenticação configurada")
            return "✅ **Sem autenticação** configurado!\n\n" + self._advance_to_next_step()
        
        else:
            logger.warning(f"⚠️ Opção inválida de segurança: {answer}")
            return "❌ Opção inválida. Digite 1, 2, 3 ou 4 (ou 'Bearer', 'API Key', 'OAuth2', 'Nenhuma'):"
    
    def _process_finalization(self, answer: str) -> str:
        """Processa finalização."""
        if answer == "1":
            # ✅ Retornar JSON com contexto claro para evitar confusão do LLM
            return f"""🎉 **Processo concluído!**

**Especificação OpenAPI em JSON:**

```json
{self.builder.get_json()}
```

💡 **Próximos passos:** Use esta especificação para integração com ferramentas ou processamento adicional."""
        elif answer == "2":
            # ✅ Retornar YAML com contexto claro
            return f"""🎉 **Processo concluído!**

**Especificação OpenAPI em YAML:**

```yaml
{self.builder.get_yaml()}
```

💡 **Próximos passos:** Salve este YAML para uso em integrações."""
        elif answer == "3":
            stats = self.builder.get_stats()
            return f"📊 **Estatísticas:**\n" + "\n".join([f"- {k}: {v}" for k, v in stats.items()])
        elif answer == "4":
            return "🎉 **Especificação OpenAPI concluída com sucesso!**"
        else:
            return "❌ Opção inválida. Digite 1, 2, 3 ou 4:"
    
    def _finalize_current_endpoint(self) -> str:
        """Finaliza o endpoint atual."""
        logger.info(f"🔧 Finalizando endpoint com dados: {self.current_endpoint_data}")
        endpoint = OpenAPIEndpoint(**self.current_endpoint_data)
        logger.info(f"✅ Endpoint criado: method={endpoint.method}, path={endpoint.path}, summary={endpoint.summary}")
        self.builder.add_endpoint(endpoint)
        self.current_endpoint_data = {}
        
        return f"✅ Endpoint adicionado com sucesso!\n\n" + self.get_next_question()
    
    def _advance_to_next_step(self) -> str:
        """Avança para o próximo passo."""
        current_index = self.conversation_flow.index(self.current_step)
        if current_index < len(self.conversation_flow) - 1:
            self.current_step = self.conversation_flow[current_index + 1]
            return self.get_next_question()
        else:
            return "🎉 Processo concluído!"
    
    def get_current_spec(self) -> Dict[str, Any]:
        """Retorna a especificação atual."""
        return self.builder.get_spec()
    
    def get_progress(self) -> Dict[str, Any]:
        """Retorna progresso atual."""
        return {
            "current_step": self.current_step,
            "completed_steps": self.conversation_flow[:self.conversation_flow.index(self.current_step)],
            "remaining_steps": self.conversation_flow[self.conversation_flow.index(self.current_step) + 1:],
            "progress_percentage": (self.conversation_flow.index(self.current_step) / len(self.conversation_flow)) * 100,
            "stats": self.builder.get_stats()
        }
