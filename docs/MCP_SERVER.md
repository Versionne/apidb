# 🔌 MCP Server - Documentação Completa

## 📋 Índice

- [O que é MCP?](#o-que-é-mcp)
- [Arquitetura](#arquitetura)
- [Instalação](#instalação)
- [Configuração](#configuração)
- [Uso](#uso)
- [Integração com Clientes](#integração-com-clientes)
- [API Reference](#api-reference)
- [Troubleshooting](#troubleshooting)
- [Exemplos Práticos](#exemplos-práticos)

---

## 🎯 O que é MCP?

**MCP (Model Context Protocol)** é um protocolo padrão que permite que agentes LLM (Large Language Models) acessem ferramentas e recursos externos de forma estruturada e segura.

### Por que usar MCP?

- ✅ **Padronização**: Protocolo universal para ferramentas de IA
- ✅ **Segurança**: Controle granular de permissões
- ✅ **Escalabilidade**: Adicione ferramentas sem modificar o agente
- ✅ **Interoperabilidade**: Funciona com Claude, ChatGPT, Cursor, etc.

### Como funciona?

```
┌─────────────────┐
│   LLM Agent     │  (Claude Desktop, ChatGPT, etc.)
│                 │
└────────┬────────┘
         │ 1. User request
         │
         v
┌─────────────────┐
│   MCP Server    │  (Nosso servidor)
│                 │
└────────┬────────┘
         │ 2. Tool call
         │
         v
┌─────────────────┐
│   MCP Handler   │  (Traduz para API interna)
│                 │
└────────┬────────┘
         │ 3. HTTP POST
         │
         v
┌─────────────────┐
│   FastAPI       │  (Nossa plataforma)
│   /api/v1/*     │
└────────┬────────┘
         │ 4. Process & Transform
         │
         v
┌─────────────────┐
│   LLM Agent     │  (Resposta ao usuário)
│   (Response)    │
└─────────────────┘
```

---

## 🏗️ Arquitetura

### Componentes

```
verssione-ai/
├── app/mcp/
│   ├── server.py         # MCP Server principal
│   ├── handler.py        # Processa requisições
│   ├── schemas.py        # Pydantic models
│   └── README.md         # Documentação interna
│
├── run_mcp_server.py     # Script standalone
│
└── docker-entrypoint.sh  # Integração Docker
```

### Fluxo de Dados

1. **Agente LLM** → Envia chamada de tool via MCP
2. **MCP Server** → Recebe e valida a requisição
3. **MCP Handler** → Traduz para chamada HTTP interna
4. **FastAPI** → Processa (import + transform)
5. **LLM Transformer** → Analisa com IA
6. **MCP Handler** → Formata resposta
7. **Agente LLM** → Recebe resultado

---

## 📥 Instalação

### Opção 1: Docker (Recomendado)

O MCP Server já está integrado ao Docker!

```bash
# 1. Configure .env
echo "ENABLE_MCP_SERVER=true" >> .env

# 2. Inicie
docker-compose up -d

# 3. Verifique
docker-compose logs --tail=10 api
# Deve mostrar:
# ✅ MCP Server: ENABLED
# 🔌 MCP Server started (PID: X)
```

### Opção 2: Standalone (Desenvolvimento)

```bash
# 1. Instale dependências
pip install mcp==1.0.0 jsonschema anyio

# 2. Configure .env
cp example.env .env
nano .env
# Configure:
# ENABLE_MCP_SERVER=true
# API_BASE_URL=http://localhost:8000

# 3. Execute
python run_mcp_server.py
```

---

## ⚙️ Configuração

### Variáveis de Ambiente

```env
# ============================================
# MCP Server
# ============================================

# Ativa/desativa MCP Server
ENABLE_MCP_SERVER=true

# Nome do servidor (para identificação)
MCP_SERVER_NAME=verssione-ai-openapi-importer

# Versão do servidor
MCP_SERVER_VERSION=1.0.0

# URL da API interna (para chamadas HTTP)
API_BASE_URL=http://localhost:8000
```

### Settings (app/configs/settings.py)

```python
class MCPSettings(BaseSettings):
    """Configurações do MCP Server."""
    
    enable_mcp_server: bool = Field(
        False, 
        title="Enable MCP Server"
    )
    
    mcp_server_name: str = Field(
        "verssione-ai-openapi-importer",
        title="MCP Server Name"
    )
    
    mcp_server_version: str = Field(
        "1.0.0",
        title="MCP Server Version"
    )
    
    api_base_url: str = Field(
        "http://localhost:8000",
        title="API Base URL"
    )
```

---

## 🚀 Uso

### 1. Ativar MCP Server

```bash
# Via .env
echo "ENABLE_MCP_SERVER=true" >> .env
docker-compose restart api

# Verificar status
docker-compose logs --tail=20 api | grep MCP
```

### 2. Testar Localmente

```bash
# Instalar MCP client (para testes)
pip install mcp

# Executar teste
python test_mcp_local.py
```

### 3. Integrar com Cliente MCP

Veja seção [Integração com Clientes](#integração-com-clientes)

---

## 🔗 Integração com Clientes

### Claude Desktop

#### 1. Localizar arquivo de configuração

**macOS:**
```bash
~/Library/Application Support/Claude/claude_desktop_config.json
```

**Windows:**
```
%APPDATA%\Claude\claude_desktop_config.json
```

**Linux:**
```bash
~/.config/Claude/claude_desktop_config.json
```

#### 2. Adicionar configuração

```json
{
  "mcpServers": {
    "verssione-ai-openapi-importer": {
      "command": "python",
      "args": [
        "/caminho/absoluto/para/verssione-ai/run_mcp_server.py"
      ],
      "env": {
        "ENABLE_MCP_SERVER": "true",
        "API_BASE_URL": "http://localhost:8000",
        "OPENAI_API_KEY": "sk-...",
        "LLM_PROVIDER": "openai"
      }
    }
  }
}
```

**⚠️ Importante:**
- Use **caminho absoluto** para `run_mcp_server.py`
- Configure as API Keys no `env`
- Certifique-se que a API está rodando (`docker-compose up -d`)

#### 3. Reiniciar Claude Desktop

Feche completamente e reabra o Claude Desktop.

#### 4. Testar

```
Você: Importe a API do Swagger Petstore e me mostre o YAML.

Claude: [Detecta automaticamente a tool import_openapi]
Claro! Vou importar a API do Swagger Petstore para você...

[Resultado com YAML gerado]
```

---

### Cursor IDE

```json
// .cursor/mcp_servers.json
{
  "mcpServers": {
    "verssione-ai": {
      "command": "python",
      "args": ["/caminho/para/run_mcp_server.py"],
      "env": {
        "ENABLE_MCP_SERVER": "true",
        "API_BASE_URL": "http://localhost:8000"
      }
    }
  }
}
```

---

### ChatGPT (com plugins)

```json
{
  "name": "verssione-ai-openapi-importer",
  "schema_version": "v1",
  "api": {
    "type": "mcp",
    "url": "http://localhost:8000/mcp"
  }
}
```

---

## 📡 API Reference

### Tool: `import_openapi`

Importa e transforma especificação OpenAPI em YAML customizado.

#### Input Schema

```json
{
  "mode": "json" | "url" | "domain",
  "query": {
    // Varia conforme o mode
  },
  "integration_name": "string (opcional)",
  "display_name": "string (opcional)",
  "categories": ["string", "string"] // (opcional)
}
```

#### Mode: JSON

```json
{
  "mode": "json",
  "query": {
    "openapi": "3.1.0",
    "info": {
      "title": "My API",
      "version": "1.0.0"
    },
    "paths": {
      "/users": {
        "get": {
          "summary": "List users"
        }
      }
    }
  },
  "integration_name": "my_api",
  "categories": ["crm", "users"]
}
```

#### Mode: URL

```json
{
  "mode": "url",
  "query": {
    "url": "https://petstore3.swagger.io/api/v3/openapi.json"
  },
  "integration_name": "petstore"
}
```

#### Mode: Domain (Auto-discovery)

```json
{
  "mode": "domain",
  "query": {
    "domain": "https://api.example.com"
  },
  "integration_name": "example_api",
  "display_name": "Example API",
  "categories": ["ecommerce", "payments"]
}
```

#### Output Schema

```json
{
  "success": true,
  "integration_name": "my_api",
  "yaml_content": "my_api:\n  display_name: My API\n  ...",
  "metadata": {
    "version": "3.1.0",
    "title": "My API",
    "base_url": "https://api.example.com",
    "auth_mode": "BEARER",
    "endpoints_count": 5,
    "saved_to_file": true,
    "file_path": "yaml/my_api.yaml"
  },
  "message": "OpenAPI importado e transformado com sucesso."
}
```

---

## 🔧 Troubleshooting

### MCP Server não inicia

**Problema:** Logs não mostram "MCP Server started"

**Soluções:**

1. Verificar variável de ambiente
```bash
grep ENABLE_MCP_SERVER .env
# Deve mostrar: ENABLE_MCP_SERVER=true
```

2. Verificar logs detalhados
```bash
docker-compose logs --tail=50 api | grep -i mcp
```

3. Verificar dependências
```bash
docker-compose exec api python -c "import mcp; print(mcp.__version__)"
```

4. Reconstruir container
```bash
docker-compose down
docker-compose up -d --build
```

---

### Claude Desktop não vê a tool

**Problema:** Tool `import_openapi` não aparece no Claude

**Soluções:**

1. Verificar caminho absoluto
```json
{
  "command": "python",
  "args": ["/Users/SEU_USER/verssione-ai/run_mcp_server.py"]
  // ❌ NÃO use caminho relativo: "./run_mcp_server.py"
  // ✅ USE caminho absoluto completo
}
```

2. Verificar API rodando
```bash
curl http://localhost:8000/health
# Deve retornar: {"status": "healthy", ...}
```

3. Verificar logs do Claude Desktop

**macOS:**
```bash
tail -f ~/Library/Logs/Claude/mcp.log
```

4. Reiniciar Claude Desktop completamente
- Fechar aplicação
- Matar processo: `killall Claude`
- Reabrir

---

### Erro: "API Base URL not accessible"

**Problema:** MCP Handler não consegue chamar a API

**Soluções:**

1. Verificar API Base URL
```bash
grep API_BASE_URL .env
# Para Docker: http://localhost:8000
# Para rede: http://IP:8000
```

2. Testar conectividade
```bash
curl http://localhost:8000/api/v1/openapi/import/url \
  -H "Content-Type: application/json" \
  -d '{"url": "https://petstore3.swagger.io/api/v3/openapi.json"}'
```

3. Verificar firewall/rede

---

### Timeout nas requisições

**Problema:** MCP Handler timeout ao chamar API

**Soluções:**

1. Aumentar timeout HTTP
```env
HTTP_TIMEOUT=60  # .env
```

2. Usar modelo LLM mais rápido
```env
OPENAI_MODEL=gpt-4o-mini  # Mais rápido que gpt-4o
```

3. Verificar logs de debug
```env
LOG_LEVEL=DEBUG
```

---

## 📚 Exemplos Práticos

### Exemplo 1: Import via URL

**Prompt para Claude:**
```
Importe a API do Swagger Petstore (https://petstore3.swagger.io/api/v3/openapi.json) 
e me mostre quantos endpoints ela tem.
```

**Resultado esperado:**
```yaml
swagger_petstore:
  display_name: Swagger Petstore - OpenAPI 3.0
  auth_config:
    mode: BEARER
    # ...
  syncs:
    - name: pet_findByStatus
      # ... (13 endpoints no total)
```

---

### Exemplo 2: Import com customização

**Prompt para Claude:**
```
Importe a API do domínio https://api.github.com 
com o nome "GitHub API" e categorias "dev" e "vcs".
```

**Resultado esperado:**
```yaml
github_api:
  display_name: GitHub API
  categories:
    - dev
    - vcs
  # ...
```

---

### Exemplo 3: Análise de autenticação

**Prompt para Claude:**
```
Importe a API https://api.stripe.com/openapi.json 
e me diga que tipo de autenticação ela usa.
```

**Resultado esperado:**
```
A API da Stripe usa autenticação do tipo BEARER (Bearer Token).
Configuração detectada:
- Tipo: http
- Esquema: bearer
- Header: Authorization
```

---

### Exemplo 4: Detecção de paginação

**Prompt para Claude:**
```
Analise a API do Notion (https://api.notion.com/openapi.json) 
e me diga quais endpoints têm paginação.
```

**Resultado esperado:**
```yaml
notion:
  syncs:
    - name: databases_query
      pagination:
        enabled: true
        type: cursor
        cursor_param: start_cursor
        size_param: page_size
```

---

## 🎯 Casos de Uso

### Para Desenvolvedores

**Cenário:** Preciso integrar uma API de terceiros rapidamente.

**Solução:**
```
"Importe a API https://api.example.com e gere o YAML de integração"
```

Claude usa MCP → Retorna YAML pronto → Economiza horas de trabalho manual.

---

### Para Product Managers

**Cenário:** Quero entender as capacidades de uma API antes de decidir integrá-la.

**Solução:**
```
"Analise a API do Salesforce e me diga:
- Quantos endpoints tem
- Que tipo de autenticação usa
- Se tem rate limits
- Quais categorias de recursos disponibiliza"
```

---

### Para Agentes IA Autônomos

**Cenário:** Um agente precisa descobrir e integrar APIs dinamicamente.

**Solução:**
```python
# O agente pode chamar automaticamente
import_openapi(
    mode="domain",
    query={"domain": "https://discovered-api.com"}
)
```

---

## 🔐 Segurança

### Boas Práticas

1. **API Keys no ambiente**
```bash
# ✅ BOM
export OPENAI_API_KEY=sk-...

# ❌ RUIM
# API key hardcoded no código
```

2. **Validação de input**
- MCP Handler valida todos os inputs
- Pydantic schemas garantem type safety

3. **Rate limiting**
- Configure `request_limits` na API
- Evite abusos

4. **Logs seguros**
- Não logue API keys
- Sanitize dados sensíveis

---

## 📊 Performance

### Benchmarks

| Operação | Tempo Médio |
|----------|-------------|
| MCP Server startup | ~2s |
| Tool call (JSON mode) | 10-15s |
| Tool call (URL mode) | 15-25s |
| Tool call (Domain mode) | 20-35s |

### Otimizações

- ✅ Cliente HTTP assíncrono (`httpx`)
- ✅ Cache de prompts LLM
- ✅ Singleton settings
- ✅ Conexão HTTP reutilizável

---

## 🚀 Roadmap

### v1.1
- [ ] Suporte a múltiplas tools
- [ ] Streaming de respostas
- [ ] Cache de resultados

### v1.2
- [ ] Autenticação JWT para MCP
- [ ] Métricas de uso
- [ ] Dashboard de monitoramento

### v2.0
- [ ] MCP Server distribuído
- [ ] Load balancing
- [ ] Multi-tenancy

---

## 📖 Recursos Adicionais

### Documentação Oficial MCP
- [Especificação MCP](https://modelcontextprotocol.io)
- [GitHub MCP](https://github.com/modelcontextprotocol/servers)

### Exemplos de MCP Servers
- [MCP Server Examples](https://github.com/modelcontextprotocol/servers/tree/main/examples)

### Nossa Documentação
- [README.md](../README.md) - Documentação principal
- [PROJETO_COMPLETO.md](PROJETO_COMPLETO.md) - Documentação técnica completa
- [MCP_QUICKSTART.md](MCP_QUICKSTART.md) - Guia rápido de 2 minutos

---

## 🤝 Contribuindo

Encontrou um bug ou tem uma sugestão?

1. Abra uma issue no GitHub
2. Descreva o problema/sugestão
3. Se possível, inclua exemplos
4. Contribua com um PR!

---

## 📄 Licença

MIT License - Veja [LICENSE](../LICENSE)

---

## 👤 Suporte

- **GitHub Issues:** [verssione-ai/issues](https://github.com/verssione-ai/issues)
- **Email:** support@verssione.ai
- **Discord:** [Verssione AI Community](https://discord.gg/verssione-ai)

---

**Versão:** 1.0.0  
**Última atualização:** Janeiro 2025  
**Status:** ✅ Production Ready

---

<div align="center">

**🔌 Conectando LLMs ao mundo real com MCP! 🤖**

[Voltar ao topo](#-mcp-server---documentação-completa) · [Quickstart](MCP_QUICKSTART.md) · [Projeto Completo](PROJETO_COMPLETO.md)

</div>

