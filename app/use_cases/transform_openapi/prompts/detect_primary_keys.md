Analise este schema e identifique as chaves primárias (PKs) dos objetos retornados.

ESPECIFICAÇÃO:
{spec}

Retorne um JSON com array de strings:
{{
    "primary_keys": ["id", "uuid", "code", ...]
}}

Exemplos de PKs comuns: id, uuid, code, key, identifier

Se não identificar PKs, retorne {{"primary_keys": []}}

