# Extraction Format Instructions

Analise a documentação e extraia as informações no formato JSON:

```json
{
    "base_url": {
        "value": "https://api.exemplo.com/v1",
        "confidence": 0.95,
        "evidence": "Encontrado em: 'Base URL: https://api.exemplo.com/v1'"
    },
    "auth_mode": {
        "value": "API_KEY",
        "confidence": 0.8,
        "evidence": "Documentação menciona 'X-API-Key header'"
    },
    "auth_params": {
        "value": {"header_name": "X-API-Key", "param_name": "api_key"},
        "confidence": 0.8,
        "evidence": "Header X-API-Key mencionado na seção de autenticação"
    },
    "auth_in": {
        "value": "header",
        "confidence": 0.9,
        "evidence": "API Key é enviada no header"
    },
    "categories": {
        "value": ["finance", "erp"],
        "confidence": 0.7,
        "evidence": "Sistema de gestão financeira"
    },
    "request_limits": {
        "value": {"requests_per_second": 10, "requests_per_minute": 100},
        "confidence": 0.6,
        "evidence": "Rate limit mencionado: 10 req/s"
    },
    "endpoints_found": 15,
    "endpoints_preview": [
        {"method": "GET", "path": "/users", "summary": "Lista usuários"},
        {"method": "POST", "path": "/users", "summary": "Cria usuário"},
        {"method": "GET", "path": "/users/{id}", "summary": "Busca usuário por ID"}
    ],
    "extraction_notes": "Documentação bem estruturada, alta confiança geral",
    "source_type": "swagger"
}
```

## Regras de Confiança

- **0.9-1.0**: Valor explícito e claro na documentação
- **0.7-0.9**: Valor inferido com alta certeza
- **0.5-0.7**: Valor inferido com incerteza
- **0.0-0.5**: Valor incerto ou ausente

## Valores Válidos

### auth_mode
- OAUTH2, OAUTH1, API_KEY, BASIC_AUTH, BEARER, NONE

### auth_in
- header, query, body

## Importante

- Seja conservador na confiança
- Inclua evidence com trechos exatos da documentação
- endpoints_preview deve ter no máximo 5 exemplos
- Se não encontrar um campo, omita ou use null
