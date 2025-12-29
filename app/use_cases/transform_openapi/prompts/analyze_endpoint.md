Analise este endpoint da API e retorne informações estruturadas.

ENDPOINT: {method} {path}

ESPECIFICAÇÃO COMPLETA:
{spec}

**INSTRUÇÕES IMPORTANTES:**

1. **Analise TODOS os parâmetros** do endpoint:
   - Parâmetros em `parameters` com `in: "query"`, `in: "path"`, `in: "header"`
   - Parâmetros no `requestBody` (body parameters)

2. **Identifique parâmetros temporais/de filtro** que devem ir para a seção `incremental`:
   - Parâmetros de data/timestamp (ex: `updated_at`, `modified_date`, `createdAfter`, `modifiedBefore`, `startDate`, `endDate`)
   - Parâmetros de filtro temporal (ex: `since`, `before`, `after`, `from`, `to`)
   - Parâmetros de cursor (ex: `cursor`, `next_cursor`, `page_token`)

3. **Determine a localização dos parâmetros:**
   - `query`: parâmetros na URL (ex: `?updated_at=2024-01-01`)
   - `body`: parâmetros no corpo da requisição (JSON)

4. **Detecte o tipo de sincronização incremental:**
   - `date_range`: quando há parâmetros de data/range temporal
   - `cursor`: quando há parâmetro de cursor para paginação
   - `timestamp`: quando há apenas um parâmetro de timestamp
   - `none`: quando não há suporte a sincronização incremental

5. **Identifique configurações de paginação:**
   - Parâmetros de página (ex: `page`, `pagina`, `offset`, `skip`)
   - Parâmetros de tamanho (ex: `limit`, `page_size`, `per_page`, `registros_por_pagina`)

Retorne um JSON com a seguinte estrutura completa:
{{
    "name": "nome_do_endpoint_em_snake_case",
    "summary": "resumo curto do endpoint (opcional)",
    "description": "descrição clara do que o endpoint faz",
    "pagination": {{
        "enabled": true|false,
        "page_param": "nome_parametro_pagina",
        "page_size_param": "nome_parametro_tamanho",
        "default_page_size": numero_padrao,
        "in": "query|body",
        "body_key": "chave_body_se_in_body"
    }},
    "incremental": {{
        "enabled": true|false,
        "type": "date_range|cursor|timestamp|none",
        "date_format": "formato_data (ex: yyyy-MM-dd)",
        "in": "query|body",
        "body_key": "chave_body_se_in_body",
        "start_date_param": "parametro_data_inicio",
        "end_date_param": "parametro_data_fim",
        "max_interval_days": numero_ou_null,
        "cursor_param": "parametro_cursor_se_aplicavel"
    }},
    "response_key": "chave_principal_da_resposta_ou_null",
    "response_type": "array|object",
    "pk": ["campo_chave_primaria"],
    "tags": ["tags do endpoint"],
    "schema_properties": {{
        "campo1": {{
            "type": "string|integer|boolean|...",
            "description": "descrição do campo",
            "example": "exemplo"
        }}
    }}
}}

**ATENÇÃO ESPECIAL À SEÇÃO PAGINAÇÃO:**
- **SEMPRE** verifique se há parâmetros de paginação em `parameters` ou `requestBody`
- Parâmetros de página: `page`, `pagina`, `pageNumber`, `p`, `pg`
- Parâmetros de tamanho: `limit`, `size`, `page_size`, `pageSize`, `tamanho_pagina`, `per_page`, `registros_por_pagina`
- Parâmetros de offset: `offset`, `skip`, `start`
- Se encontrar parâmetros de paginação, configure `pagination.enabled = true`

**Exemplos de mapeamento para pagination:**

1. **Paginação com página e tamanho:**
```json
"parameters": [
  {{"name": "pagina", "in": "query", "schema": {{"type": "integer", "default": 1}}}},
  {{"name": "tamanho_pagina", "in": "query", "schema": {{"type": "integer", "default": 100}}}}
]
```
→ `pagination`: `{{"enabled": true, "page_param": "pagina", "page_size_param": "tamanho_pagina", "default_page_size": 100, "in": "query"}}`

2. **Paginação com offset e limit:**
```json
"parameters": [
  {{"name": "offset", "in": "query"}},
  {{"name": "limit", "in": "query", "schema": {{"default": 50}}}}
]
```
→ `pagination`: `{{"enabled": true, "page_param": "offset", "page_size_param": "limit", "default_page_size": 50, "in": "query"}}`

**ATENÇÃO ESPECIAL À SEÇÃO INCREMENTAL:**
- **SEMPRE** verifique se há parâmetros com `in: "query"` ou no `requestBody`
- Se houver parâmetros temporais (datas, timestamps), configure `incremental.enabled = true`
- Identifique corretamente onde os parâmetros estão (`query` vs `body`)
- Se estiverem no body, identifique a chave correta (ex: `param`, `filters`, `data`)

**Exemplos de mapeamento para incremental:**

1. **Query parameters:**
```json
"parameters": [
  {{"name": "modifiedAfter", "in": "query"}},
  {{"name": "modifiedBefore", "in": "query"}}
]
```
→ `incremental`: `{{"enabled": true, "type": "date_range", "in": "query", "start_date_param": "modifiedAfter", "end_date_param": "modifiedBefore"}}`

2. **Body parameters:**
```json
"requestBody": {{
  "content": {{"application/json": {{
    "schema": {{
      "properties": {{
        "param": {{
          "properties": {{
            "filtrar_por_data_de": {{"type": "string"}},
            "filtrar_por_data_ate": {{"type": "string"}}
          }}
        }}
      }}
    }}
  }}}}
}}
```
→ `incremental`: `{{"enabled": true, "type": "date_range", "in": "body", "body_key": "param", "start_date_param": "filtrar_por_data_de", "end_date_param": "filtrar_por_data_ate"}}`

Seja preciso e conservador nas inferências. Se não tiver certeza sobre algum campo, deixe como `null` ou `false`.

