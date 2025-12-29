Analise este endpoint e identifique se suporta sincronização incremental.

ESPECIFICAÇÃO:
{spec}

**REGRAS IMPORTANTES:**

1. **SEMPRE** verifique se o endpoint possui parâmetros com `in: "query"` ou parâmetros no `requestBody` (body)
2. Se houver parâmetros relacionados a **datas** (ex: `updated_at`, `modified_date`, `last_updated`, `createdAfter`, `modifiedBefore`, etc.), o endpoint DEVE ter sincronização incremental habilitada
3. Se houver parâmetros de **filtro temporal** ou **range de datas**, configure-os na seção incremental
4. Identifique o formato da data utilizado (ex: `yyyy-MM-dd`, `dd-MM-yyyy`, ISO 8601, timestamp)
5. Detecte se os parâmetros estão em `query` ou `body` e configure `in` corretamente

Retorne um JSON com:
{{
    "enabled": true|false,
    "type": "date_range|cursor|timestamp|none",
    "date_format": "formato_da_data (ex: yyyy-MM-dd, dd-MM-yyyy, ISO 8601)",
    "in": "query|body",
    "body_key": "chave_do_body_se_in_for_body (ex: param, filters, data)",
    "start_date_param": "nome_do_parametro_data_inicio (ex: startDate, modifiedAfter, updated_from)",
    "end_date_param": "nome_do_parametro_data_fim (ex: endDate, modifiedBefore, updated_to)",
    "max_interval_days": numero_maximo_dias_intervalo_ou_null,
    "cursor_param": "parametro_cursor_se_type_for_cursor"
}}

**Exemplos de detecção:**

1. **Parâmetros de data em query:**
```json
"parameters": [
  {{"name": "modifiedAfter", "in": "query", "schema": {{"type": "string", "format": "date"}}}},
  {{"name": "modifiedBefore", "in": "query", "schema": {{"type": "string", "format": "date"}}}}
]
```
→ Resultado: `{{"enabled": true, "type": "date_range", "in": "query", "start_date_param": "modifiedAfter", "end_date_param": "modifiedBefore", "date_format": "yyyy-MM-dd"}}`

2. **Parâmetros de data em body:**
```json
"requestBody": {{
  "content": {{
    "application/json": {{
      "schema": {{
        "properties": {{
          "param": {{
            "type": "object",
            "properties": {{
              "filtrar_por_data_de": {{"type": "string"}},
              "filtrar_por_data_ate": {{"type": "string"}}
            }}
          }}
        }}
      }}
    }}
  }}
}}
```
→ Resultado: `{{"enabled": true, "type": "date_range", "in": "body", "body_key": "param", "start_date_param": "filtrar_por_data_de", "end_date_param": "filtrar_por_data_ate", "date_format": "dd-MM-yyyy"}}`

3. **Sem parâmetros temporais:**
```json
"parameters": [
  {{"name": "status", "in": "query", "schema": {{"type": "string"}}}}
]
```
→ Resultado: `{{"enabled": false}}`

**Campos opcionais:**
- Se não houver `end_date_param`, deixe como `null`
- Se não for possível determinar `max_interval_days`, deixe como `null`
- Se `in` for `query`, `body_key` deve ser `null`
- Se `type` não for `date_range`, os campos de data podem ser `null`

Se não suportar sync incremental, retorne {{"enabled": false}}

