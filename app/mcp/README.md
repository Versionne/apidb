# MCP (Model Context Protocol) Module

Expõe a API de importação de OpenAPI para agentes LLM.

## 📁 Estrutura

```
app/mcp/
├── schemas.py    # Schemas Pydantic (ImportOpenAPIInput/Output)
├── handler.py    # MCPHandler - processa requisições
├── server.py     # MCP Server principal
└── README.md     # Este arquivo
```

## 🎯 Tool Exposta

### `import_openapi`

Importa e transforma OpenAPI em YAML customizado.

**Input:**
```json
{
  "mode": "json|url|domain",
  "query": {...},
  "integration_name": "optional",
  "display_name": "optional",
  "categories": ["optional"]
}
```

**Output:**
```json
{
  "success": true,
  "integration_name": "my_api",
  "yaml_content": "...",
  "metadata": {...},
  "message": "..."
}
```

## 🚀 Como usar

1. Ative no `.env`:
```env
ENABLE_MCP_SERVER=true
API_BASE_URL=http://localhost:8000
```

2. Execute:
```bash
python run_mcp_server.py
```
