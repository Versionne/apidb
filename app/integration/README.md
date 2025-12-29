# Integration Pipeline

Pipeline determinístico para criação de integrações de API.

## Princípio Arquitetural

> **Python controla o fluxo, LLM processa conteúdo.**

O pipeline segue etapas fixas e previsíveis. O LLM é usado apenas para:
- Extração de informações de documentação não estruturada
- Geração de perguntas humanizadas
- Interpretação de respostas do usuário

## Índice

1. [Arquitetura](#arquitetura)
2. [Fluxo de Etapas](#fluxo-de-etapas)
3. [Estrutura de Arquivos](#estrutura-de-arquivos)
4. [API Endpoints](#api-endpoints)
5. [Modelos de Dados](#modelos-de-dados)
6. [Web Scraping](#web-scraping)
7. [Prompts](#prompts)
8. [Testes](#testes)

---

## Arquitetura

```
┌─────────────────────────────────────────────────────────────────────┐
│                     INTEGRATION PIPELINE                            │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────────────────┐ │
│  │   Router    │───▶│  Pipeline   │───▶│   IntegrationState     │ │
│  │  (FastAPI)  │    │ Controller  │    │   (Pydantic Models)    │ │
│  └─────────────┘    └──────┬──────┘    └─────────────────────────┘ │
│                            │                                        │
│         ┌──────────────────┼──────────────────┐                    │
│         ▼                  ▼                  ▼                    │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐            │
│  │  LLMClient  │    │   Parsers   │    │ WebScraper  │            │
│  │  (LiteLLM)  │    │  (Pydantic) │    │ (Playwright)│            │
│  └─────────────┘    └─────────────┘    └─────────────┘            │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

### Componentes

| Componente | Responsabilidade |
|------------|------------------|
| **Router** | Endpoints REST, validação de requests |
| **Pipeline** | Orquestra etapas, gerencia estado |
| **State** | Estado centralizado da integração |
| **LLMClient** | Chamadas ao LLM via LiteLLM |
| **Parsers** | Validação e estruturação de dados |
| **WebScraper** | Extração de documentação HTML |

---

## Fluxo de Etapas

O pipeline possui **9 etapas** sequenciais:

```
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│ 1. IDENTIFI- │───▶│  2. IMPORT   │───▶│ 3. EXTRACT   │
│    CATION    │    │              │    │              │
└──────────────┘    └──────────────┘    └──────────────┘
       │                   │                   │
       │            ┌──────┴──────┐            │
       │            ▼             ▼            ▼
       │     ┌───────────┐ ┌───────────┐ ┌──────────────┐
       │     │   URL     │ │  Arquivo  │ │ 4. CLARIFI-  │
       │     │ (Swagger  │ │ (upload)  │ │    CATION    │
       │     │  ou HTML) │ │           │ │              │
       │     └───────────┘ └───────────┘ └──────────────┘
       │                                        │
       ▼                                        ▼
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│ 5. ENDPOINTS │───▶│ 6. ENDPOINT  │───▶│  7. REVIEW   │
│   DISCOVERY  │    │   DETAILS    │    │              │
└──────────────┘    └──────────────┘    └──────────────┘
                                               │
                                               ▼
                    ┌──────────────┐    ┌──────────────┐
                    │ 8. VALIDATION│───▶│ 9. COMPLETED │
                    │              │    │              │
                    └──────────────┘    └──────────────┘
```

### Descrição das Etapas

| Etapa | Nome | Descrição |
|-------|------|-----------|
| 1 | **IDENTIFICATION** | Coleta nome, descrição, logo da integração |
| 2 | **IMPORT** | Recebe documentação (arquivo ou URL) |
| 3 | **EXTRACTION** | Extrai base_url, auth, endpoints automaticamente |
| 4 | **CLARIFICATION** | Pergunta ao usuário quando confiança < 70% |
| 5 | **ENDPOINTS_DISCOVERY** | Descobre endpoints adicionais |
| 6 | **ENDPOINT_DETAILS** | Refina detalhes de endpoints |
| 7 | **REVIEW** | Usuário revisa/edita YAML gerado |
| 8 | **VALIDATION** | Valida integridade do YAML |
| 9 | **COMPLETED** | Exporta integração final |

---

## Estrutura de Arquivos

```
app/integration/
├── __init__.py              # Exports públicos
├── README.md                # Esta documentação
├── state.py                 # Modelos de estado (Pydantic)
├── pipeline.py              # Controlador principal
├── llm_client.py            # Cliente LLM (LiteLLM)
├── parsers/
│   ├── __init__.py
│   ├── base.py              # Classes base de parsers
│   ├── identification.py    # Parser de identificação
│   ├── extraction.py        # Parser de extração
│   ├── clarification.py     # Parser de clarificação
│   └── endpoints.py         # Parser de endpoints
└── prompts/
    ├── extraction_system.md    # System prompt de extração
    ├── extraction_format.md    # Formato JSON de extração
    ├── endpoints_format.md     # Formato JSON de endpoints
    ├── question_templates.md   # Templates de perguntas
    ├── interpret_response.md   # Interpretar respostas
    └── generate_question.md    # Gerar perguntas dinâmicas
```

---

## API Endpoints

### Base URL: `/api/v1/integration`

### 1. Iniciar Integração

```http
POST /start
Content-Type: application/json

{
  "display_name": "Conta Azul",
  "description": "Sistema de gestão financeira para PMEs"
}
```

**Response:**
```json
{
  "success": true,
  "session_id": "abc123-...",
  "step": "import",
  "next_action": "continue",
  "message": "Integração 'Conta Azul' identificada. Agora envie a documentação.",
  "progress_percentage": 11.1
}
```

### 2. Importar Documentação

#### Via URL:
```http
POST /{session_id}/import
Content-Type: application/json

{
  "source_type": "url",
  "url": "https://developers.contaazul.com/reference"
}
```

#### Via Upload:
```http
POST /{session_id}/upload
Content-Type: multipart/form-data

file: <arquivo.json>
```

**Response (sucesso com clarificação):**
```json
{
  "success": true,
  "session_id": "abc123-...",
  "step": "clarification",
  "next_action": "ask_user",
  "question": "Qual é a **URL base** da API?\n\n_Exemplo: https://api.contaazul.com/v1_",
  "question_field": "base_url",
  "fields_pending": ["base_url", "auth_mode"],
  "extraction_preview": {
    "base_url": "https://api.contaazul.com",
    "auth_mode": "OAUTH2",
    "endpoints_found": 15
  },
  "progress_percentage": 33.3
}
```

### 3. Responder Clarificação

```http
POST /{session_id}/chat
Content-Type: application/json

{
  "message": "https://api.contaazul.com/v1",
  "field": "base_url"
}
```

### 4. Revisar YAML

```http
POST /{session_id}/review
Content-Type: application/json

{
  "action": "confirm"
}
```

Ações disponíveis:
- `view` - Apenas visualizar
- `edit` - Editar YAML (enviar `yaml_content`)
- `confirm` - Confirmar e exportar

### 5. Obter Estado

```http
GET /{session_id}/state
```

### 6. Obter YAML

```http
GET /{session_id}/yaml
```

### 7. Exportar

```http
POST /{session_id}/export
```

### 8. Cancelar

```http
DELETE /{session_id}
```

---

## Modelos de Dados

### IntegrationState

Estado centralizado da integração:

```python
class IntegrationState(BaseModel):
    session_id: str
    current_step: str = "identification"

    # Identificação
    display_name: Optional[FieldConfidence] = None
    description: Optional[FieldConfidence] = None
    slug: Optional[str] = None
    logo_url: Optional[str] = None

    # Conexão
    base_url: Optional[FieldConfidence] = None
    auth_mode: Optional[FieldConfidence] = None  # OAUTH2, API_KEY, BEARER, BASIC_AUTH, NONE
    auth_params: Optional[FieldConfidence] = None
    auth_in: Optional[FieldConfidence] = None    # header, query, body

    # Endpoints
    endpoints: List[EndpointConfig] = []

    # Controle
    fields_needing_clarification: List[str] = []
    clarification_history: List[Dict] = []

    # YAML
    yaml_draft: Optional[Dict] = None
```

### FieldConfidence

Cada campo extraído tem um nível de confiança:

```python
class FieldConfidence(BaseModel):
    value: Any
    confidence: float  # 0.0 a 1.0
    source: str        # "extracted", "user_input", "web_scraper"
```

**Threshold:** Se `confidence < 0.7`, o pipeline pede clarificação ao usuário.

### PipelineResponse

Resposta padronizada de todas as etapas:

```python
class PipelineResponse(BaseModel):
    success: bool
    session_id: str
    step: PipelineStep
    yaml_update: Optional[Dict] = None
    next_action: str  # "continue", "ask_user", "done", "error"
    question: Optional[str] = None
    question_field: Optional[str] = None
    fields_pending: List[str] = []
    extraction_preview: Optional[Dict] = None
    errors: List[str] = []
    message: Optional[str] = None
    progress_percentage: float
```

---

## Web Scraping

Quando o usuário envia uma URL de documentação HTML (não Swagger/OpenAPI):

```
URL → HTTP Fetch → Content-Type?
                      │
         ┌────────────┴────────────┐
         ▼                         ▼
   application/json          text/html
         │                         │
         ▼                         ▼
   Parse JSON              PlaywrightEngine
   swagger/openapi?        (renderiza JS)
         │                         │
    ┌────┴────┐                    ▼
    ▼         ▼              ContentExtractor
  Yes        No              (extrai endpoints)
    │         │                    │
    ▼         ▼                    ▼
Extração   Erro           DocumentationCrawler
Determ.                   (navega múltiplas páginas)
                                   │
                                   ▼
                          merge_documentation()
                          (deduplica endpoints)
```

### Componentes de Web Scraping

| Componente | Arquivo | Função |
|------------|---------|--------|
| **PlaywrightEngine** | `services/web_scraper/playwright_engine.py` | Renderiza páginas com JavaScript |
| **ContentExtractor** | `services/web_scraper/content_extractor.py` | Extrai base_url, auth, endpoints de HTML |
| **DocumentationCrawler** | `services/web_scraper/documentation_crawler.py` | Navega entre páginas de documentação |

### Estratégias de Extração

O `ContentExtractor` usa múltiplas estratégias:

1. **Padrões Regex** - Detecta `GET /api/v1/users` no texto
2. **Code Blocks** - Extrai de exemplos curl/fetch
3. **Tabelas HTML** - Parse de tabelas de endpoints
4. **Elementos Semânticos** - Classes como `.endpoint`, `.api-method`
5. **Navegação Lateral** - Links de menu de APIs

---

## Prompts

Os prompts são separados em arquivos `.md` na pasta `prompts/`:

| Arquivo | Uso |
|---------|-----|
| `extraction_system.md` | System prompt para análise de docs |
| `extraction_format.md` | Formato JSON esperado na extração |
| `endpoints_format.md` | Formato JSON para endpoints |
| `question_templates.md` | Templates para perguntas de clarificação |
| `interpret_response.md` | Interpretar respostas do usuário |
| `generate_question.md` | Gerar perguntas dinâmicas |

### Carregamento

Os prompts são carregados via `PromptLoader`:

```python
from app.utils.prompt_loader import PromptLoader

loader = PromptLoader(Path("app/integration/prompts"))
prompt = loader.load("extraction_format")
```

---

## Testes

### Teste Rápido de Sintaxe

```bash
python3 -m py_compile app/integration/pipeline.py
python3 -m py_compile app/integration/llm_client.py
```

### Teste de Imports

```bash
python3 -c "
from app.integration import IntegrationPipeline, IntegrationState, PipelineStep
print('Imports OK')
"
```

### Teste de Prompts

```bash
python3 -c "
from app.utils.prompt_loader import PromptLoader
from pathlib import Path

loader = PromptLoader(Path('app/integration/prompts'))

for name in ['extraction_format', 'endpoints_format', 'question_templates']:
    content = loader.load(name)
    print(f'{name}: {len(content)} chars')
"
```

### Teste E2E via API

```bash
# 1. Iniciar integração
curl -X POST http://localhost:8000/api/v1/integration/start \
  -H "Content-Type: application/json" \
  -d '{"display_name": "Pet Store API", "description": "API de exemplo para testes"}'

# 2. Importar Swagger (URL pública de teste)
curl -X POST http://localhost:8000/api/v1/integration/{SESSION_ID}/import \
  -H "Content-Type: application/json" \
  -d '{"source_type": "url", "url": "https://petstore.swagger.io/v2/swagger.json"}'

# 3. Ver estado
curl http://localhost:8000/api/v1/integration/{SESSION_ID}/state

# 4. Ver YAML gerado
curl http://localhost:8000/api/v1/integration/{SESSION_ID}/yaml
```

---

## Configuração

### Variáveis de Ambiente

```bash
# LLM Provider (obrigatório)
LLM_PROVIDER=litellm
LITELLM_PRIMARY_MODEL=gemini/gemini-1.5-pro

# Ou OpenAI
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4

# Playwright (opcional, para web scraping)
PLAYWRIGHT_HEADLESS=true
```

### Dependências

```bash
# Core
pip install fastapi pydantic litellm httpx pyyaml

# Web Scraping (opcional)
pip install playwright beautifulsoup4 html2text
playwright install chromium
```

---

## Exemplo de Conversa Completa

```
Usuário: Quero criar uma integração com a API do ContaAzul
Sistema: [POST /start] → session_id: abc123

Usuário: Aqui está a documentação: https://developers.contaazul.com/reference
Sistema: [POST /import] → Detectou HTML, usando Playwright...
         Extraído: 45 endpoints, base_url detectada

         "Encontrei a URL https://api.contaazul.com como base. Está correta?"

Usuário: Sim, está correto
Sistema: [POST /chat] → Confirmou base_url

         "Qual tipo de autenticação essa API usa?
          1. API Key
          2. OAuth2
          3. Bearer Token
          ..."

Usuário: OAuth2
Sistema: [POST /chat] → Configurou auth_mode: OAUTH2

         "Revise o YAML gerado e confirme quando estiver pronto."

Usuário: [Revisa YAML no modal]
Sistema: [POST /review action=confirm] → Validando...

         "Integração exportada com sucesso! 45 endpoints configurados."
```

---

## Limitações Conhecidas

1. **PDF/DOCX**: Parsing de documentos binários ainda não implementado
2. **Rate Limits**: Web scraping não respeita rate limits automaticamente
3. **Autenticação de Docs**: Não suporta docs que requerem login
4. **Cache**: Pipelines são mantidos em memória (não persistidos)

---

## Próximos Passos

- [ ] Persistência de sessões em Redis/PostgreSQL
- [ ] Parsing de PDF com PyMuPDF
- [ ] Validação de endpoints via chamada real
- [ ] Suporte a WebSockets para progresso em tempo real
