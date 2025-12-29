# MCP Server - Guia Rápido

## 🚀 Início Rápido (2 minutos)

### 1. Ative MCP no .env

```bash
echo "ENABLE_MCP_SERVER=true" >> .env
```

### 2. Inicie o Docker (MCP inicia automaticamente!)

```bash
docker-compose up -d --build
```

**✨ O MCP Server agora inicia AUTOMATICAMENTE junto com a API!**

### 3. Verifique os logs

```bash
docker-compose logs --tail=15 api

# Você deve ver:
# ✅ MCP Server: ENABLED
# 📡 Starting both FastAPI and MCP Server...
# 🔌 MCP Server started (PID: X)
# 🌐 Starting FastAPI...
```

### 4. Integrar com Claude Desktop

#### macOS:
```bash
# Edite:
# ~/Library/Application Support/Claude/claude_desktop_config.json

{
  "mcpServers": {
    "verssione-ai-openapi-importer": {
      "command": "python",
      "args": [
        "/Users/SEU_USER/verssione-ai/run_mcp_server.py"
      ],
      "env": {
        "ENABLE_MCP_SERVER": "true",
        "API_BASE_URL": "http://localhost:8000"
      }
    }
  }
}
```

#### Windows:
```
%APPDATA%\Claude\claude_desktop_config.json
```

### 5. Reinicie Claude Desktop

### 6. Teste no Claude

```
Você: Importe a API do Swagger Petstore e me mostre o YAML gerado.

Claude: [Usa a tool import_openapi automaticamente]
```

---

## 🔧 Ativar/Desativar MCP

### Ativar:
```bash
# Edite .env
ENABLE_MCP_SERVER=true

# Reinicie
docker-compose restart api
```

### Desativar:
```bash
# Edite .env
ENABLE_MCP_SERVER=false

# Reinicie
docker-compose restart api
```

---

## 📖 Exemplos de Prompts

### Import via URL:
```
Importe a API desta URL: https://petstore3.swagger.io/api/v3/openapi.json
```

### Import com customização:
```
Importe a API do domínio https://api.example.com 
com o nome "My CRM API" 
e categorias "crm" e "sales"
```

### Análise da API:
```
Importe a API do Swagger Petstore e me diga:
- Quantos endpoints tem
- Qual tipo de autenticação usa
- Se tem paginação
```

---

## 🎯 Como Funciona

```
┌──────────────────┐
│ docker-compose   │
│      up          │
└────────┬─────────┘
         │
         v
┌──────────────────┐
│ ENABLE_MCP_      │
│ SERVER=true?     │
└────┬──────┬──────┘
     │      │
  YES│      │NO
     v      v
┌─────────┐ ┌──────────────┐
│FastAPI  │ │FastAPI only  │
│  +      │ │              │
│MCP      │ │              │
└─────────┘ └──────────────┘
```

---

## 🔧 Troubleshooting

### MCP Server não inicia?
```bash
# Verifique logs
docker-compose logs --tail=30 api

# Verifique .env
grep ENABLE_MCP_SERVER .env

# Deve mostrar: ENABLE_MCP_SERVER=true
```

### API não está acessível?
```bash
# Testar API
curl http://localhost:8000/health

# Deve retornar: {"status": "healthy", ...}
```

### Claude Desktop não vê a tool?
1. Verifique o caminho absoluto no config
2. Reinicie Claude Desktop completamente
3. Verifique se a API está rodando: `docker-compose ps`

---

## 📚 Documentação Completa

Veja: [`docs/MCP_SERVER.md`](docs/MCP_SERVER.md)

---

## 🆕 O que mudou?

**Antes:**
- Precisava rodar `python run_mcp_server.py` manualmente
- MCP separado do Docker

**Agora (v1.0):**
- ✅ MCP inicia automaticamente no Docker
- ✅ Controlado via variável `ENABLE_MCP_SERVER`
- ✅ Zero configuração adicional
- ✅ Logs integrados

---

**Versão:** 1.0.0  
**Data:** 2025-01-16

