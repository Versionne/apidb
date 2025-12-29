# Endpoints Extraction Format

Extraia os endpoints no formato JSON:

```json
{
    "endpoints": [
        {
            "path": "/users",
            "method": "GET",
            "summary": "Lista todos os usuários",
            "description": "Retorna lista paginada de usuários ativos",
            "pagination": {
                "type": "offset",
                "page_param": "page",
                "page_size_param": "per_page",
                "default_page_size": 50
            },
            "incremental": {
                "type": "date_range",
                "date_field": "updated_at",
                "start_date_param": "updated_since",
                "end_date_param": "updated_until"
            },
            "response_key": "data",
            "response_type": "array",
            "pk": "id",
            "schema_properties": {
                "id": {"type": "integer", "description": "ID único do usuário"},
                "name": {"type": "string", "description": "Nome completo"},
                "email": {"type": "string", "format": "email"},
                "created_at": {"type": "string", "format": "date-time"}
            },
            "tags": ["users"],
            "path_params": [],
            "query_params": [
                {"name": "page", "type": "integer", "required": false},
                {"name": "per_page", "type": "integer", "required": false}
            ],
            "confidence": 0.9
        },
        {
            "path": "/users/{id}",
            "method": "GET",
            "summary": "Busca usuário por ID",
            "description": "Retorna detalhes de um usuário específico",
            "pagination": null,
            "incremental": null,
            "response_key": null,
            "response_type": "object",
            "pk": "id",
            "schema_properties": {
                "id": {"type": "integer"},
                "name": {"type": "string"},
                "email": {"type": "string", "format": "email"}
            },
            "tags": ["users"],
            "path_params": ["id"],
            "query_params": [],
            "confidence": 0.95
        }
    ],
    "total_found": 15,
    "extraction_complete": true,
    "notes": "API bem documentada. Alguns endpoints internos foram ignorados.",
    "common_tags": ["users", "products", "orders"]
}
```

## Regras de Extração

### 1. PAGINATION - Detecte o tipo:
- **offset**: usa page/limit ou skip/take
- **cursor**: usa cursor/after/before
- **page**: usa page/per_page
- **none**: sem paginação

### 2. INCREMENTAL - Detecte se suporta sync incremental:
- **date_range**: filtro por data (updated_at, modified_since)
- **cursor**: cursor para mudanças incrementais
- **none**: não suporta

### 3. RESPONSE_KEY - Identifique onde estão os dados:
- "data", "items", "results", "records"
- null se resposta é direta (sem wrapper)

### 4. PK (Primary Key) - Identifique o campo único:
- Geralmente "id", "uuid", "code"
- Use o campo que identifica unicamente o registro

### 5. SCHEMA_PROPERTIES - Extraia campos da resposta:
- Tipos: string, integer, number, boolean, array, object
- Formatos: date, date-time, email, uri, uuid

### 6. CONFIDENCE (0.0-1.0):
- **0.9+**: Endpoint documentado com exemplos
- **0.7-0.9**: Endpoint documentado sem exemplos
- **0.5-0.7**: Endpoint inferido
