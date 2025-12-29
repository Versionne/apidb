"""
Implementação: Transformador Semântico com LLM

Usa um LLM para fazer análise semântica e transformação
de OpenAPI para formato customizado.

Otimizado com processamento paralelo controlado para APIs grandes.
"""
import json
import logging
import asyncio
import time
from typing import Dict, Any, List, Tuple
from app.interfaces.openapi_transformer import IOpenAPITransformer
from app.interfaces.llm_provider import ILLMProvider, LLMMessage
from app.domains.transformation_context import TransformationContext
from app.domains.custom_integration_spec import (
    CustomIntegrationSpec,
    AuthConfig,
    AuthMode,
    PaginationConfig,
    IncrementalConfig,
    ResponseConfig,
    EndpointSync,
    PaginationType,
    IncrementalType
)
from app.configs.settings import llm_generation_settings
from app.utils.prompt_loader import format_prompt, load_prompt

logger = logging.getLogger(__name__)


class LLMSemanticTransformer(IOpenAPITransformer):
    """
    Transformador semântico que usa LLM para análise inteligente.
    
    Este transformador delega a análise para um LLM que identifica
    padrões, estruturas e metadados da API de forma inteligente.
    """
    
    def __init__(
        self,
        llm_provider: ILLMProvider,
        temperature: float = None,
        analysis_temperature: float = None,
        max_tokens: int = None,
        max_concurrent_requests: int = 10,  # Novo parâmetro
        enable_parallel_processing: bool = True  # Novo parâmetro
    ):
        """
        Inicializa o transformador.
        
        Args:
            llm_provider: Provider de LLM a ser usado
            temperature: Temperatura padrão (usa settings se None)
            analysis_temperature: Temperatura para análises (usa settings se None)
            max_tokens: Máximo de tokens (usa settings se None)
            max_concurrent_requests: Máximo de requisições simultâneas (padrão: 10)
            enable_parallel_processing: Habilitar processamento paralelo (padrão: True)
        """
        self.llm = llm_provider
        self.temperature = temperature or llm_generation_settings.llm_temperature
        self.analysis_temperature = analysis_temperature or llm_generation_settings.llm_analysis_temperature
        self.max_tokens = max_tokens or llm_generation_settings.llm_max_tokens
        self.max_concurrent_requests = max_concurrent_requests
        self.enable_parallel_processing = enable_parallel_processing
        self._semaphore = asyncio.Semaphore(max_concurrent_requests)
    
    async def _call_llm_with_debug(
        self,
        messages: List[LLMMessage],
        purpose: str,
        temperature: float = None,
        as_json: bool = True
    ) -> Dict[str, Any]:
        """Helper para chamar LLM com logs detalhados."""
        temp = temperature or self.temperature
        
        logger.debug(f"\n   🤖 Chamando LLM: {purpose}")
        logger.debug(f"      Temperatura: {temp}")
        logger.debug(f"      Max tokens: {self.max_tokens}")
        
        # Log dos prompts (apenas em DEBUG)
        if logger.isEnabledFor(logging.DEBUG):
            for i, msg in enumerate(messages):
                logger.debug(f"\n      📝 Mensagem {i+1} ({msg.role}):")
                # Trunca mensagens muito longas
                content_preview = msg.content[:500] + "..." if len(msg.content) > 500 else msg.content
                logger.debug(f"         {content_preview}")
        
        try:
            if as_json:
                result = await self.llm.generate_json(messages, temperature=temp, max_tokens=self.max_tokens)
            else:
                response = await self.llm.generate(messages, temperature=temp, max_tokens=self.max_tokens)
                result = {"response": response.content}
            
            logger.debug(f"      ✅ Resposta LLM recebida")
            if logger.isEnabledFor(logging.DEBUG):
                result_preview = str(result)[:300] + "..." if len(str(result)) > 300 else str(result)
                logger.debug(f"         {result_preview}")
            
            return result
        except Exception as e:
            logger.error(f"      ❌ Erro na chamada LLM: {e}")
            raise
    
    async def _process_single_endpoint_with_retry(
        self,
        path: str,
        method: str,
        operation: Dict[str, Any],
        context: TransformationContext,
        max_retries: int = 3
    ) -> Tuple[str, str, EndpointSync]:
        """
        Processa um único endpoint com retry automático.
        
        Returns:
            Tupla (path, method, endpoint_sync)
        """
        async with self._semaphore:  # Controla concorrência
            for attempt in range(max_retries):
                try:
                    endpoint_data = await self.analyze_endpoint(path, method, operation, context)
                    endpoint_sync = self._dict_to_endpoint_sync(endpoint_data)
                    return (path, method, endpoint_sync)
                except Exception as e:
                    if attempt < max_retries - 1:
                        wait_time = 2 ** attempt  # Backoff exponencial: 1s, 2s, 4s
                        logger.warning(
                            f"         ⚠️  Tentativa {attempt + 1}/{max_retries} falhou para {method.upper()} {path}. "
                            f"Retentando em {wait_time}s... Erro: {e}"
                        )
                        await asyncio.sleep(wait_time)
                    else:
                        logger.error(
                            f"         ❌ Falha definitiva após {max_retries} tentativas para {method.upper()} {path}. "
                            f"Usando fallback. Erro: {e}"
                        )
                        # Fallback: retorna estrutura básica
                        endpoint_data = self._basic_endpoint_analysis(path, method, operation)
                        endpoint_sync = self._dict_to_endpoint_sync(endpoint_data)
                        return (path, method, endpoint_sync)
    
    async def _process_endpoints_parallel(
        self,
        context: TransformationContext,
        paths_to_process: List[str]
    ) -> Dict[str, Dict[str, EndpointSync]]:
        """
        Processa endpoints em paralelo com controle de concorrência.
        
        Args:
            context: Contexto da transformação
            paths_to_process: Lista de paths para processar
            
        Returns:
            Dicionário mapeando paths -> métodos -> EndpointSync
        """
        logger.info(f"   🚀 Modo paralelo ativado (máx {self.max_concurrent_requests} simultâneos)")
        
        # Prepara lista de tarefas
        tasks = []
        endpoint_count = 0
        for path in paths_to_process:
            methods = context.get_path_methods(path)
            if not methods:
                continue
            
            for method in methods:
                operation = context.get_operation(path, method)
                if not operation:
                    continue
                
                task = self._process_single_endpoint_with_retry(
                    path, method, operation, context
                )
                tasks.append(task)
                endpoint_count += 1
        
        logger.info(f"   📊 Total de endpoints a processar: {endpoint_count}")
        logger.info(f"   ⏱️  Tempo estimado: ~{endpoint_count * 2 / self.max_concurrent_requests:.0f}s (vs ~{endpoint_count * 2:.0f}s sequencial)")
        
        # Processa com barra de progresso
        start_time = time.time()
        syncs = {}
        completed = 0
        
        # Processa em batches para melhor controle
        batch_size = self.max_concurrent_requests * 2
        for i in range(0, len(tasks), batch_size):
            batch = tasks[i:i + batch_size]
            batch_results = await asyncio.gather(*batch, return_exceptions=True)
            
            for result in batch_results:
                completed += 1
                
                if isinstance(result, Exception):
                    logger.error(f"   ❌ Erro inesperado no processamento: {result}")
                    continue
                
                path, method, endpoint_sync = result
                
                if path not in syncs:
                    syncs[path] = {}
                syncs[path][method] = endpoint_sync
                
                # Log de progresso a cada 10%
                progress_pct = (completed / len(tasks)) * 100
                if completed % max(1, len(tasks) // 10) == 0:
                    elapsed = time.time() - start_time
                    eta = (elapsed / completed) * (len(tasks) - completed) if completed > 0 else 0
                    logger.info(
                        f"   📈 Progresso: {completed}/{len(tasks)} ({progress_pct:.1f}%) | "
                        f"Tempo decorrido: {elapsed:.1f}s | ETA: {eta:.1f}s"
                    )
        
        elapsed_total = time.time() - start_time
        logger.info(f"   ✅ Processamento paralelo concluído em {elapsed_total:.1f}s")
        logger.info(f"   🎯 Speedup: {endpoint_count * 2 / elapsed_total:.1f}x mais rápido")
        
        return syncs
    
    async def transform(
        self,
        context: TransformationContext
    ) -> CustomIntegrationSpec:
        """
        Transforma OpenAPI completo em formato customizado.
        """
        logger.info("=" * 80)
        logger.info(f"🚀 INICIANDO TRANSFORMAÇÃO SEMÂNTICA COM LLM")
        logger.info(f"   API: {context.api_title}")
        logger.info(f"   Versão OpenAPI: {context.api_version}")
        logger.info(f"   Total de endpoints: {len(context.paths)}")
        logger.info("=" * 80)
        
        # 1. Extrai informações básicas
        logger.info("\n📋 ETAPA 1: Extraindo informações básicas...")
        integration_name = context.integration_name or await self._suggest_integration_name(context)
        logger.debug(f"   ✓ Integration name: {integration_name}")
        
        display_name = context.display_name or context.api_title
        logger.debug(f"   ✓ Display name: {display_name}")
        
        categories = context.categories or await self._suggest_categories(context)
        logger.debug(f"   ✓ Categories: {categories}")
        
        # 2. Extrai configuração de autenticação
        logger.info("\n🔐 ETAPA 2: Analisando autenticação...")
        auth_config_dict = await self.extract_auth_config(context)
        auth_config = self._dict_to_auth_config(auth_config_dict)
        logger.info(f"   ✓ Auth Mode: {auth_config.mode.value}")
        if auth_config.auth_in:
            logger.debug(f"   ✓ Auth In: {auth_config.auth_in}")
        if auth_config.authorization_url:
            logger.debug(f"   ✓ Authorization URL: {auth_config.authorization_url}")
        
        # 3. Processa endpoints
        paths_to_process = context.target_endpoints or list(context.paths.keys())
        logger.info(f"\n🔍 ETAPA 3: Processando {len(paths_to_process)} paths...")
        
        # Decide entre processamento paralelo ou sequencial
        if self.enable_parallel_processing and len(paths_to_process) > 5:
            # Modo paralelo para APIs grandes (>5 endpoints)
            syncs = await self._process_endpoints_parallel(context, paths_to_process)
        else:
            # Modo sequencial para APIs pequenas ou quando paralelo está desabilitado
            logger.info(f"   🐌 Modo sequencial ativado (poucos endpoints ou paralelo desabilitado)")
            syncs = {}
            for idx, path in enumerate(paths_to_process, 1):
                methods = context.get_path_methods(path)
                
                if not methods:
                    continue
                    
                logger.info(f"\n   [{idx}/{len(paths_to_process)}] Analisando: {path}")
                syncs[path] = {}
                
                for method in methods:
                    operation = context.get_operation(path, method)
                    if not operation:
                        continue
                    
                    logger.debug(f"      → {method.upper()}: {operation.get('summary', 'sem summary')}")
                    
                    # Analisa o endpoint
                    endpoint_data = await self.analyze_endpoint(path, method, operation, context)
                    endpoint_sync = self._dict_to_endpoint_sync(endpoint_data)
                    
                    logger.debug(f"         Paginação: {endpoint_sync.pagination.enabled if endpoint_sync.pagination else False}")
                    logger.debug(f"         Incremental: {endpoint_sync.incremental.enabled if endpoint_sync.incremental else False}")
                    
                    syncs[path][method] = endpoint_sync
        
        # 4. Sugere rate limits
        logger.info("\n⏱️  ETAPA 4: Sugerindo rate limits...")
        rate_limits = await self._suggest_rate_limits(context)
        logger.debug(f"   ✓ Rate limits: {rate_limits}")
        
        # 5. Constrói especificação customizada
        logger.info("\n✅ ETAPA 5: Construindo especificação customizada...")
        # Contar total de endpoints (path + method)
        total_endpoints = sum(len(methods) for methods in syncs.values())
        logger.info(f"   ✓ {total_endpoints} endpoints em {len(syncs)} paths")
        logger.info(f"   ✓ Auth: {auth_config.mode.value}")
        logger.info("=" * 80)
        
        # Normalizar nomes do securitySchemes baseado no tipo
        normalized_components = None
        if context.components:
            normalized_components = context.components.copy()
            if "securitySchemes" in normalized_components:
                original_schemes = normalized_components["securitySchemes"]
                normalized_schemes = {}
                
                for scheme_name, scheme_data in original_schemes.items():
                    scheme_type = scheme_data.get("type", "")
                    
                    # Normalizar nome baseado no tipo
                    if scheme_type == "oauth2":
                        normalized_name = "oauth2"
                    elif scheme_type == "apiKey":
                        normalized_name = "apiKey"
                    elif scheme_type == "http" and scheme_data.get("scheme") == "bearer":
                        normalized_name = "bearer"
                    else:
                        normalized_name = scheme_name  # Manter original se não reconhecido
                    
                    normalized_schemes[normalized_name] = scheme_data
                    logger.info(f"   ✓ SecurityScheme normalizado: {scheme_name} → {normalized_name} ({scheme_type})")
                
                normalized_components["securitySchemes"] = normalized_schemes
        
        return CustomIntegrationSpec(
            integration_name=integration_name,
            display_name=display_name,
            description=context.api_description,
            categories=categories,
            auth_config=auth_config,
            base_url=context.base_url or "",
            docs_url=context.openapi_spec.get("externalDocs", {}).get("url"),
            request_limits=rate_limits,
            syncs=syncs,
            components=normalized_components
        )
    
    def _resolve_refs(self, data: Any, context: TransformationContext, depth: int = 0, max_depth: int = 10) -> Any:
        """
        Resolve recursivamente todas as referências $ref em um objeto.
        
        Args:
            data: Dados a serem resolvidos (dict, list, ou primitivo)
            context: Contexto com o OpenAPI spec completo
            depth: Profundidade atual da recursão
            max_depth: Profundidade máxima para evitar loops infinitos
            
        Returns:
            Dados com todas as referências resolvidas
        """
        if depth > max_depth:
            logger.warning(f"         ⚠️  Profundidade máxima de resolução de $ref atingida ({max_depth})")
            return data
            
        if isinstance(data, dict):
            # Se tem $ref, resolve
            if "$ref" in data:
                ref = data["$ref"]
                resolved = context.get_schema(ref)
                if resolved:
                    # Resolve recursivamente o schema referenciado
                    return self._resolve_refs(resolved, context, depth + 1, max_depth)
                else:
                    logger.debug(f"         ⚠️  Não foi possível resolver ref: {ref}")
                    return data
            
            # Resolve recursivamente cada valor do dict
            return {k: self._resolve_refs(v, context, depth + 1, max_depth) for k, v in data.items()}
            
        elif isinstance(data, list):
            # Resolve recursivamente cada item da lista
            return [self._resolve_refs(item, context, depth + 1, max_depth) for item in data]
        
        else:
            # Valores primitivos retornam como estão
            return data
    
    async def analyze_endpoint(
        self,
        path: str,
        method: str,
        operation: Dict[str, Any],
        context: TransformationContext
    ) -> Dict[str, Any]:
        """Analisa um endpoint específico."""
        system_prompt = load_prompt("system_prompt")
        
        # Resolve todos os $ref na operation antes de passar para o LLM
        resolved_operation = self._resolve_refs(operation, context)
        
        user_prompt = format_prompt(
            "analyze_endpoint",
            method=method.upper(),
            path=path,
            spec=json.dumps(resolved_operation, indent=2, ensure_ascii=False)
        )
        
        messages = [
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=user_prompt)
        ]
        
        try:
            result = await self._call_llm_with_debug(
                messages,
                purpose=f"Analisar endpoint {method.upper()} {path}",
                temperature=self.analysis_temperature
            )
            return result
        except Exception as e:
            logger.warning(f"         ⚠️  Erro ao analisar endpoint: {e}. Usando fallback.")
            # Fallback: retorna estrutura básica
            return self._basic_endpoint_analysis(path, method, operation)
    
    async def detect_pagination(
        self,
        operation: Dict[str, Any],
        context: TransformationContext
    ) -> Dict[str, Any]:
        """Detecta configuração de paginação."""
        logger.debug("         📄 Detectando paginação...")
        
        system_prompt = load_prompt("system_prompt")
        
        user_prompt = format_prompt(
            "detect_pagination",
            spec=json.dumps(operation, indent=2, ensure_ascii=False)
        )
        
        messages = [
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=user_prompt)
        ]
        
        try:
            result = await self._call_llm_with_debug(
                messages,
                purpose="Detectar paginação",
                temperature=self.temperature
            )
            return result
        except Exception as e:
            logger.warning(f"         ⚠️  Erro ao detectar paginação: {e}")
            return {"has_pagination": False}
    
    async def detect_incremental_sync(
        self,
        operation: Dict[str, Any],
        context: TransformationContext
    ) -> Dict[str, Any]:
        """Detecta configuração de sincronização incremental."""
        logger.debug("         ⏰ Detectando sync incremental...")
        
        system_prompt = load_prompt("system_prompt")
        
        user_prompt = format_prompt(
            "detect_incremental_sync",
            spec=json.dumps(operation, indent=2, ensure_ascii=False)
        )
        
        messages = [
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=user_prompt)
        ]
        
        try:
            result = await self._call_llm_with_debug(
                messages,
                purpose="Detectar sincronização incremental",
                temperature=self.temperature
            )
            return result
        except Exception as e:
            logger.warning(f"         ⚠️  Erro ao detectar sync incremental: {e}")
            return {"has_incremental": False}
    
    async def detect_primary_keys(
        self,
        schema: Dict[str, Any],
        context: TransformationContext
    ) -> List[str]:
        """Detecta chaves primárias de um schema."""
        logger.debug("         🔑 Detectando primary keys...")
        
        system_prompt = load_prompt("system_prompt")
        
        user_prompt = format_prompt(
            "detect_primary_keys",
            spec=json.dumps(schema, indent=2, ensure_ascii=False)
        )
        
        messages = [
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=user_prompt)
        ]
        
        try:
            result = await self._call_llm_with_debug(
                messages,
                purpose="Detectar chaves primárias",
                temperature=self.temperature
            )
            return result.get("primary_keys", [])
        except Exception as e:
            logger.warning(f"         ⚠️  Erro ao detectar PKs: {e}. Usando fallback.")
            # Fallback: busca campos comuns
            return self._fallback_detect_pk(schema)
    
    async def extract_auth_config(
        self,
        context: TransformationContext
    ) -> Dict[str, Any]:
        """Extrai configuração de autenticação."""
        logger.debug("      🔐 Detectando autenticação...")

        system_prompt = load_prompt("system_prompt")

        security_schemes = context.security_schemes
        servers = context.openapi_spec.get("servers", [])
        sample_body = context.sample_request_body

        # Construir spec para análise incluindo sample de requestBody
        # para detectar auth em APIs que usam credenciais no body (ex: Omie)
        spec_for_analysis = {
            "security_schemes": security_schemes,
            "servers": servers
        }

        # Se não há securitySchemes mas há padrões de auth no body, incluir sample
        if not security_schemes and sample_body:
            spec_for_analysis["sample_request_body"] = sample_body
            spec_for_analysis["hint"] = (
                "ATENÇÃO: Esta API não tem securitySchemes definido, mas pode usar "
                "autenticação via body (app_key/app_secret, api_key/api_secret). "
                "Analise o sample_request_body para identificar o padrão."
            )

        user_prompt = format_prompt(
            "extract_auth_config",
            spec=json.dumps(spec_for_analysis, indent=2, ensure_ascii=False)
        )
        
        messages = [
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=user_prompt)
        ]
        
        try:
            result = await self._call_llm_with_debug(
                messages,
                purpose="Extrair configuração de autenticação",
                temperature=self.temperature
            )
            return result
        except Exception as e:
            logger.warning(f"      ⚠️  Erro ao detectar auth com LLM: {e}. Usando fallback.")
            # Fallback: detecção básica
            return self._fallback_detect_auth(context)
    
    async def _suggest_integration_name(self, context: TransformationContext) -> str:
        """Sugere nome de integração."""
        logger.debug("      📛 Sugerindo integration name...")
        
        system_prompt = load_prompt("system_prompt")
        
        user_prompt = format_prompt(
            "suggest_integration_name",
            spec=json.dumps({
                "title": context.api_title,
                "description": context.api_description,
                "base_url": context.base_url or ""
            }, indent=2, ensure_ascii=False)
        )
        
        messages = [
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=user_prompt)
        ]
        
        try:
            result = await self._call_llm_with_debug(
                messages,
                purpose="Sugerir nome de integração",
                temperature=self.analysis_temperature
            )
            return result.get("integration_name", "api_integration")
        except Exception as e:
            logger.warning(f"      ⚠️  Erro ao sugerir nome: {e}. Usando fallback.")
            # Fallback: usa título da API
            return context.api_title.lower().replace(" ", "_").replace("-", "_")
    
    async def _suggest_categories(self, context: TransformationContext) -> List[str]:
        """Sugere categorias baseado na descrição."""
        # Por enquanto, retorna categorias genéricas
        # Pode ser melhorado com LLM
        return ["integration"]
    
    async def _suggest_rate_limits(self, context: TransformationContext) -> Dict[str, int]:
        """Sugere rate limits."""
        # Por enquanto, retorna limites conservadores
        # Pode ser melhorado com LLM analisando docs
        return {
            "per_second": 10,
            "per_minute": 100
        }
    
    def _basic_endpoint_analysis(
        self,
        path: str,
        method: str,
        operation: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Análise básica sem LLM (fallback)."""
        return {
            "name": path.replace("/", "_").strip("_"),
            "summary": operation.get("summary", ""),
            "description": operation.get("description", ""),
            "pagination": {"enabled": False},
            "incremental": {"enabled": False},
            "response_key": None,
            "response_type": "object",
            "pk": [],
            "tags": operation.get("tags", [])
        }
    
    def _fallback_detect_pk(self, schema: Dict[str, Any]) -> List[str]:
        """Detecção básica de PK sem LLM."""
        pk_candidates = ["id", "uuid", "_id", "codigo", "code", "key"]
        properties = schema.get("properties", {})
        
        found_pks = []
        for prop_name in properties.keys():
            if prop_name.lower() in pk_candidates:
                found_pks.append(prop_name)
        
        return found_pks
    
    def _fallback_detect_auth(self, context: TransformationContext) -> Dict[str, Any]:
        """Detecção básica de auth sem LLM."""
        if context.has_oauth2:
            return {"auth_mode": "OAUTH2"}
        elif context.has_api_key:
            return {"auth_mode": "API_KEY", "auth_in": "header"}
        elif context.has_bearer:
            return {"auth_mode": "BEARER", "auth_in": "header"}
        elif context.has_body_auth:
            # Detectou padrões de auth no body (ex: app_key/app_secret, client_id/client_secret)
            key_field, secret_field = context.body_auth_fields

            # Gerar labels amigáveis a partir dos nomes dos campos
            def to_label(field_name: str) -> str:
                """Converte snake_case/camelCase para label legível."""
                # snake_case -> Title Case
                if "_" in field_name:
                    return " ".join(word.capitalize() for word in field_name.split("_"))
                # camelCase -> Title Case
                import re
                words = re.findall(r'[A-Z]?[a-z]+|[A-Z]+(?=[A-Z]|$)', field_name)
                return " ".join(word.capitalize() for word in words)

            return {
                "auth_mode": "API_KEY",
                "auth_in": "body",
                "auth_params": {
                    key_field: to_label(key_field),
                    secret_field: to_label(secret_field)
                }
            }
        else:
            return {"auth_mode": "NONE"}
    
    def _dict_to_auth_config(self, data: Dict[str, Any]) -> AuthConfig:
        """Converte dicionário em AuthConfig."""
        auth_mode_str = data.get("auth_mode", "NONE")
        
        # Mapear variações de nomes do LLM para o enum AuthMode
        auth_mode_mapping = {
            "apikey": "API_KEY",
            "api_key": "API_KEY",
            "API_KEY": "API_KEY",
            "oauth2": "OAUTH2",
            "OAUTH2": "OAUTH2",
            "bearer": "BEARER",
            "BEARER": "BEARER",
            "basic": "BASIC",
            "BASIC": "BASIC",
            "none": "NONE",
            "NONE": "NONE"
        }
        
        # Normalizar o nome antes de fazer lookup
        normalized_mode = auth_mode_mapping.get(auth_mode_str, "NONE")
        
        try:
            auth_mode = AuthMode[normalized_mode]
        except KeyError:
            logger.warning(f"⚠️ Auth mode inválido: '{auth_mode_str}'. Usando NONE como fallback.")
            auth_mode = AuthMode.NONE
        
        return AuthConfig(
            mode=auth_mode,
            auth_params=data.get("auth_params"),
            auth_in=data.get("auth_in"),
            authorization_url=data.get("authorization_url"),
            token_url=data.get("token_url"),
            scope_separator=data.get("scope_separator"),
            authorization_params=data.get("authorization_params"),
            token_params=data.get("token_params"),
            refresh_params=data.get("refresh_params"),
            token_response=data.get("token_response"),
            disable_pkce=data.get("disable_pkce", False)
        )
    
    def _dict_to_endpoint_sync(self, data: Dict[str, Any]) -> EndpointSync:
        """Converte dicionário em EndpointSync."""
        # Converte pagination
        pagination_data = data.get("pagination", {})
        pagination = None
        if pagination_data.get("enabled"):
            in_location_str = pagination_data.get("in", "query")
            try:
                in_location = PaginationType[in_location_str.upper()]
            except KeyError:
                in_location = PaginationType.QUERY
                
            pagination = PaginationConfig(
                enabled=True,
                page_param=pagination_data.get("page_param"),
                page_size_param=pagination_data.get("page_size_param"),
                default_page_size=pagination_data.get("default_page_size"),
                in_location=in_location,
                body_key=pagination_data.get("body_key")
            )
        else:
            pagination = PaginationConfig(enabled=False)
        
        # Converte incremental
        incremental_data = data.get("incremental", {})
        incremental = None
        if incremental_data.get("enabled"):
            type_str = incremental_data.get("type", "date_range")
            try:
                inc_type = IncrementalType[type_str.upper()]
            except KeyError:
                inc_type = IncrementalType.DATE_RANGE
            
            in_location_str = incremental_data.get("in", "query")
            try:
                in_location = PaginationType[in_location_str.upper()]
            except KeyError:
                in_location = PaginationType.QUERY
                
            incremental = IncrementalConfig(
                enabled=True,
                type=inc_type,
                date_format=incremental_data.get("date_format"),
                in_location=in_location,
                body_key=incremental_data.get("body_key"),
                start_date_param=incremental_data.get("start_date_param"),
                end_date_param=incremental_data.get("end_date_param"),
                start_date_value=incremental_data.get("start_date_value"),
                end_date_value=incremental_data.get("end_date_value"),
                max_interval_days=incremental_data.get("max_interval_days"),
                cursor_param=incremental_data.get("cursor_param")
            )
        else:
            incremental = IncrementalConfig(enabled=False)
        
        # Converte response config
        response_config = ResponseConfig(
            response_key=data.get("response_key"),
            response_type=data.get("response_type", "object"),
            response_sub_single=data.get("response_sub_single"),
            pk=data.get("pk")
        )
        
        return EndpointSync(
            name=data.get("name", "unknown"),
            summary=data.get("summary"),
            description=data.get("description"),
            additional_body_params=data.get("additional_body_params"),
            pagination=pagination,
            incremental=incremental,
            response_config=response_config,
            schema_properties=data.get("schema_properties"),
            tags=data.get("tags"),
            depends_on=data.get("depends_on"),
            parameters=data.get("parameters")
        )

