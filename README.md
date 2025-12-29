# Verssione AI Platform v1.0

Plataforma completa para importação, conversão e transformação semântica de especificações OpenAPI usando IA.

## Visão Geral

A **Verssione AI Platform** combina duas APIs poderosas:

### 1. API REST - OpenAPI Importer
Importa e converte especificações OpenAPI padrão para YAML.

**Recursos**:
- Importação via JSON direto
- Importação via URL específica
- Auto-descoberta via domínio (22 endpoints comuns)
- Suporte a JSON e YAML

### 2. Agent API - Transformação Semântica
Transforma OpenAPI em formato customizado de integração usando IA.

**Recursos**:
- Análise semântica com LLM (Claude 3.5 Sonnet / GPT-4o / GPT-4o-mini)
- Detecção automática de paginação
- Detecção de sincronização incremental
- Identificação de chaves primárias
- Extração de configuração de autenticação
- Suporte a OAuth2 e API Key
- Prompts configuráveis em Markdown

## Arquitetura

```
┌─────────────────────────────────────────────────────┐
│              Verssione AI Platform                  │
├─────────────────────┬───────────────────────────────┤
│     API REST        │       Agent API                │
│  (OpenAPI Import)   │  (IA Semantic Transform)       │
├─────────────────────┼───────────────────────────────┤
│  Presentation       │  Presentation                  │
│  Application        │  Application                   │
│  Domain             │  Domain                        │
│  Infrastructure     │  Infrastructure                │
└─────────────────────┴───────────────────────────────┘
```

**Princípios**:
- Clean Architecture
- SOLID
- Modularidade
- Dependency Inversion

[📚 Documentação Completa da Arquitetura](docs/NEW_ARCHITECTURE.md)

## Instalação Rápida

### Pré-requisitos
- Python 3.11+
- pip

### Instalação

```bash
# 1. Clone o repositório
git clone https://github.com/your-org/verssione-ai.git
cd verssione-ai

# 2. Instale dependências
make install

# 3. (Opcional) Instale LLM providers para Agent API
make install-llm

# 4. Configure variáveis de ambiente
cp config.example.env .env
# Edite .env e adicione suas chaves de API

# 5. Execute
make run
```

Acesse: http://localhost:8000/docs

## Docker

```bash
# Build
make docker-build

# Run
make docker-up

# Acesse
open http://localhost:8000/docs
```

## Uso

### API REST: Importar OpenAPI

#### 1. Via JSON Direto

```bash
curl -X POST "http://localhost:8000/api/v1/openapi/import/json" \
  -H "Content-Type: application/json" \
  -d '{
    "openapi": "3.0.0",
    "info": {"title": "My API", "version": "1.0.0"},
    "paths": {"/users": {"get": {"responses": {"200": {"description": "OK"}}}}}
  }'
```

#### 2. Via URL

```bash
curl -X POST "http://localhost:8000/api/v1/openapi/import/url" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://api.example.com/openapi.json"}'
```

#### 3. Via Auto-descoberta (Domínio)

```bash
curl -X POST "http://localhost:8000/api/v1/openapi/import/domain" \
  -H "Content-Type: application/json" \
  -d '{"domain": "https://api.example.com"}'
```

### Agent API: Transformação Semântica

```bash
curl -X POST "http://localhost:8000/api/v1/agent/transform/openapi-to-custom" \
  -H "Content-Type: application/json" \
  -d '{
    "openapi_spec": {
      "openapi": "3.0.0",
      "info": {"title": "Users API", "version": "1.0.0"},
      "servers": [{"url": "https://api.example.com"}],
      "paths": {
        "/users": {
          "get": {
            "parameters": [
              {"name": "page", "in": "query", "schema": {"type": "integer"}},
              {"name": "limit", "in": "query", "schema": {"type": "integer"}}
            ]
          }
        }
      },
      "components": {
        "securitySchemes": {
          "ApiKey": {
            "type": "apiKey",
            "in": "header",
            "name": "X-API-Key"
          }
        }
      }
    },
    "integration_name": "users_api",
    "display_name": "Users API",
    "categories": ["users"],
    "llm_provider": "anthropic"
  }'
```

[📖 Quickstart Agent API](docs/QUICKSTART_AGENT.md)

## Formato Customizado de Saída

O Agent API transforma OpenAPI padrão em um formato enriquecido:

```yaml
users_api:
  display_name: Users API
  description: API for managing users
  categories:
    - users
    - integration
  auth_mode: API_KEY
  auth_params:
    api_key: API Key
  auth_in: header
  proxy:
    base_url: https://api.example.com
  request_limits:
    per_second: 10
    per_minute: 100
  syncs:
    /users:
      get:
        name: users
        summary: List users
        pagination:
          enabled: true
          page_param: page
          page_size_param: limit
          default_page_size: 50
          in: query
        incremental:
          enabled: false
        response_key: users
        response_type: array
        pk:
          - id
        schema_properties:
          id:
            type: integer
          name:
            type: string
          email:
            type: string
            format: email
```

Veja exemplos completos em [`openapi-yamls/`](openapi-yamls/):
- [`contaazul-oauth2.yaml`](openapi-yamls/contaazul-oauth2.yaml) - OAuth2
- [`omie-apikey.yaml`](openapi-yamls/omie-apikey.yaml) - API Key

## Estrutura do Projeto

```
app/
├── api/                    # Camada de Apresentação
│   └── v1/
│       └── openapi_import_router.py  # Endpoints REST
│
├── use_cases/              # Camada de Aplicação (Lógica de Negócio)
│   ├── import_openapi/     # Feature: Importar OpenAPI
│   │   ├── schemas.py      # Input/Output DTOs
│   │   └── use_case.py     # Lógica: buscar e validar
│   │
│   └── transform_openapi/  # Feature: Transformar com IA
│       ├── prompts/        # Templates de prompts em .md
│       ├── schemas.py      # Input/Output DTOs
│       └── use_case.py     # Lógica: análise semântica
│
├── domains/                # Camada de Domínio (Entidades)
│   ├── openapi_spec.py     # Entidade: Especificação OpenAPI
│   └── custom_integration_spec.py  # Entidade: Formato customizado
│
├── interfaces/             # Abstrações (Portas)
│   ├── llm_provider.py     # Interface: Provider de LLM
│   ├── openapi_fetcher.py  # Interface: Buscar OpenAPI
│   └── openapi_transformer.py  # Interface: Transformar
│
├── implementations/        # Camada de Infraestrutura (Adaptadores)
│   ├── llm_providers/
│   │   ├── anthropic_provider.py   # Concreto: Claude
│   │   └── openai_provider.py      # Concreto: GPT-4
│   ├── fetchers/
│   │   └── http_openapi_fetcher.py # Concreto: Buscar via HTTP
│   └── transformers/
│       └── llm_semantic_transformer.py  # Concreto: Transformar com LLM
│
├── factories/              # Factories (Criação de objetos)
│   ├── llm_factory.py      # Cria LLM providers
│   ├── fetcher_factory.py  # Cria fetchers
│   └── transformer_factory.py  # Cria transformers
│
├── commons/                # Componentes compartilhados
│   ├── openapi_processor/
│   │   └── processor.py    # Orquestrador principal
│   └── exceptions/         # Exceções customizadas
│
├── configs/                # Configurações
│   ├── settings.py         # 5 classes de settings (modular)
│   └── constants.py        # Constantes
│
├── utils/                  # Utilitários
│   └── prompt_loader.py    # Carrega prompts .md (Singleton)
│
└── dependencies.py         # Dependency Injection (FastAPI)
```

## LLM Providers

### Anthropic (Claude)

```bash
# Instalar
pip install anthropic

# Configurar
export LLM_PROVIDER=anthropic
export ANTHROPIC_API_KEY=sk-ant-...
export ANTHROPIC_MODEL=claude-3-5-sonnet-20241022  # Padrão
```

**Modelos disponíveis:**
- `claude-3-5-sonnet-20241022` (padrão - melhor qualidade)
- `claude-3-opus-20240229` (mais avançado)
- `claude-3-sonnet-20240229` (balanced)
- `claude-3-haiku-20240307` (rápido e econômico)

**Obter chave**: https://console.anthropic.com/

### OpenAI (GPT)

```bash
# Instalar
pip install openai tiktoken

# Configurar
export LLM_PROVIDER=openai
export OPENAI_API_KEY=sk-...
export OPENAI_MODEL=gpt-4o-mini  # Padrão (econômico)
```

**Modelos disponíveis:**
- `gpt-4o-mini` (padrão - econômico, $0.15/$0.60 por 1M tokens)
- `gpt-4o` (recomendado - melhor custo-benefício)
- `gpt-4-turbo` (stable)
- `gpt-4` (clássico)

**Obter chave**: https://platform.openai.com/

## Comandos Make

```bash
make help           # Ver todos os comandos

# Instalação
make install        # Dependências produção
make dev-install    # Dependências desenvolvimento
make install-llm    # LLM providers

# Execução
make run            # Servidor local
make docker-build   # Build imagem Docker
make docker-up      # Rodar com Docker Compose
make docker-down    # Parar containers

# Qualidade
make test           # Rodar testes
make test-cov       # Testes com cobertura
make lint           # Linting
make format         # Formatação
make type-check     # Verificação de tipos
make quality        # Tudo acima

# Utilitários
make clean          # Limpar arquivos temporários
```

## Endpoints da API

### API REST

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| POST | `/api/v1/openapi/import/json` | Importar de JSON direto |
| POST | `/api/v1/openapi/import/url` | Importar de URL específica |
| POST | `/api/v1/openapi/import/domain` | Auto-descoberta via domínio |
| GET | `/api/v1/openapi/health` | Health check |

### Agent API

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| POST | `/api/v1/agent/transform/openapi-to-custom` | Transformação semântica |
| GET | `/api/v1/agent/transform/health` | Health check + providers |

### Geral

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| GET | `/` | Informações da plataforma |
| GET | `/health` | Health check geral |
| GET | `/docs` | Swagger UI |
| GET | `/redoc` | ReDoc |

## Documentação Interativa

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **OpenAPI JSON**: http://localhost:8000/openapi.json

## Exemplos

### Python

```python
import requests

# API REST
response = requests.post(
    'http://localhost:8000/api/v1/openapi/import/domain',
    json={'domain': 'https://api.github.com'}
)
print(response.json()['yaml'])

# Agent API
response = requests.post(
    'http://localhost:8000/api/v1/agent/transform/openapi-to-custom',
    json={
        'openapi_spec': {...},
        'llm_provider': 'anthropic'
    }
)
print(response.json()['yaml'])
```

### JavaScript

```javascript
// API REST
const response = await fetch('http://localhost:8000/api/v1/openapi/import/json', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({
    openapi: '3.0.0',
    info: {title: 'My API', version: '1.0.0'},
    paths: {}
  })
});
const data = await response.json();
console.log(data.yaml);

// Agent API
const agentResponse = await fetch('http://localhost:8000/api/v1/agent/transform/openapi-to-custom', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({
    openapi_spec: {...},
    llm_provider: 'anthropic'
  })
});
const agentData = await agentResponse.json();
console.log(agentData.yaml);
```

## Testes

```bash
# Todos os testes
make test

# Com cobertura
make test-cov

# Específico
pytest tests/agent/ -v
```

## Desenvolvimento

### Estrutura de Módulos

Cada módulo (API e Agent) segue Clean Architecture:

```
módulo/
├── domain/          # Entidades e interfaces
├── application/     # Use cases
├── infrastructure/  # Implementações
└── presentation/    # Routes e schemas
```

### Adicionar Novo LLM Provider

1. Implementar `ILLMProvider` em `src/agent/infrastructure/llm/`
2. Registrar no factory em `src/agent/presentation/routes/transformation.py`

### Adicionar Novo Transformador

1. Implementar `ISemanticTransformer` em `src/agent/infrastructure/transformers/`
2. Usar no use case

## Troubleshooting

### Erro: "Could not find a version that satisfies..."

```bash
# Atualizar pip
pip install --upgrade pip

# Reinstalar dependências
pip install -r requirements.txt
```

### Erro: "Provider SDK não instalado"

```bash
# Instalar provider específico
make install-llm
```

### Erro: "API Key inválida"

Verifique `.env`:
```bash
cat .env | grep API_KEY
```
## Licença

MIT License - veja [LICENSE](LICENSE)

## Suporte

- 📚 Documentação: [docs/](docs/)
- 🐛 Issues: GitHub Issues
- 💬 Discussions: GitHub Discussions
- 📧 Email: suporte@verssione.ai

## Changelog

### v1.0.0 (2025-10-15)
- 🎉 **Release Oficial v1.0**
- ✨ Agent API com transformação semântica usando IA
- 🏗️ Arquitetura completa: Clean Architecture + SOLID + DDD + Vertical Slice
- 🤖 Suporte a Claude 3.5 Sonnet (Anthropic) e GPT-4o/GPT-4o-mini (OpenAI)
- 💰 GPT-4o-mini como modelo padrão OpenAI (até 200x mais econômico)
- 🔍 Detecção automática de paginação, sync incremental e PKs
- 📁 Arquitetura modular com Bounded Contexts
- 📝 Sistema de prompts separados em Markdown (.md)
- 🔧 Prompt Loader com cache e singleton pattern
- ⚙️ Settings modular (5 classes separadas por contexto)
- 💉 Dependency Injection completo
- 🎯 Use Cases organizados por feature
- 🚀 Auto-descoberta para 22 endpoints comuns
- 📄 Suporte nativo a YAML e JSON
- ✅ Formato JSON direto no endpoint `/import/json`
- 🔧 Detecção inteligente de formato (extensão + Content-Type)
- 🐳 Docker Compose completo com health checks
- 🔒 Configuração via variáveis de ambiente (.env)
- ⚙️ LLM configurável (provider, model, temperature, max_tokens)
- 📚 Documentação profissional completa

---

