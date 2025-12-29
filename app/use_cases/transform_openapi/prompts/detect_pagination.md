Analise este endpoint e identifique se possui paginação.

ESPECIFICAÇÃO:
{spec}

**REGRAS IMPORTANTES:**

1. **SEMPRE** verifique se o endpoint possui parâmetros de paginação em `parameters` com `in: "query"` ou no `requestBody`
2. Identifique parâmetros comuns de paginação:
   - **Página**: `page`, `pagina`, `pageNumber`, `p`, `pg`
   - **Tamanho**: `limit`, `size`, `page_size`, `pageSize`, `tamanho_pagina`, `per_page`, `perPage`, `registros_por_pagina`
   - **Offset**: `offset`, `skip`, `start`
   - **Cursor**: `cursor`, `next_cursor`, `page_token`, `after`, `before`

3. Determine o tipo de paginação:
   - `page`: quando há parâmetros de página e tamanho (ex: page + limit, pagina + tamanho_pagina)
   - `offset`: quando há offset/skip + limit
   - `cursor`: quando há cursor/token para próxima página
   - `none`: quando não há parâmetros de paginação

4. Identifique onde os parâmetros estão: `query` ou `body`

5. Detecte valores padrão dos parâmetros

Retorne um JSON com a seguinte estrutura:
{{
    "enabled": true|false,
    "type": "page|offset|cursor|none",
    "in": "query|body",
    "body_key": "chave_do_body_se_in_for_body (ex: param, filters, data)",
    "page_param": "nome_do_parametro_pagina (ex: page, pagina, pageNumber)",
    "page_size_param": "nome_do_parametro_tamanho (ex: limit, size, tamanho_pagina, page_size)",
    "default_page_size": valor_padrao_do_tamanho_ou_null,
    "offset_param": "nome_do_parametro_offset_se_type_for_offset",
    "cursor_param": "nome_do_parametro_cursor_se_type_for_cursor"
}}

**Exemplos de detecção:**

1. **Paginação por página (query):**
```json
"parameters": [
  {{"name": "pagina", "in": "query", "schema": {{"type": "integer", "default": 1}}}},
  {{"name": "tamanho_pagina", "in": "query", "schema": {{"type": "integer", "default": 100}}}}
]
```
→ Resultado: `{{"enabled": true, "type": "page", "in": "query", "page_param": "pagina", "page_size_param": "tamanho_pagina", "default_page_size": 100}}`

2. **Paginação por offset (query):**
```json
"parameters": [
  {{"name": "offset", "in": "query", "schema": {{"type": "integer"}}}},
  {{"name": "limit", "in": "query", "schema": {{"type": "integer", "default": 50}}}}
]
```
→ Resultado: `{{"enabled": true, "type": "offset", "in": "query", "offset_param": "offset", "page_size_param": "limit", "default_page_size": 50}}`

3. **Paginação por cursor:**
```json
"parameters": [
  {{"name": "cursor", "in": "query", "schema": {{"type": "string"}}}},
  {{"name": "limit", "in": "query", "schema": {{"type": "integer", "default": 20}}}}
]
```
→ Resultado: `{{"enabled": true, "type": "cursor", "in": "query", "cursor_param": "cursor", "page_size_param": "limit", "default_page_size": 20}}`

4. **Sem paginação:**
```json
"parameters": [
  {{"name": "status", "in": "query", "schema": {{"type": "string"}}}}
]
```
→ Resultado: `{{"enabled": false}}`

**Campos opcionais:**
- Se não houver `page_size_param`, deixe como `null`
- Se não for possível determinar `default_page_size`, deixe como `null`
- Se `in` for `query`, `body_key` deve ser `null`
- Se `type` for `page`, `offset_param` e `cursor_param` devem ser `null`
- Se `type` for `offset`, `page_param` e `cursor_param` devem ser `null`
- Se `type` for `cursor`, `page_param` e `offset_param` devem ser `null`

Se não houver paginação, retorne `{{"enabled": false}}`

