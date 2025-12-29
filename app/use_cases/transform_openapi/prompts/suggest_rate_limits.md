Analise a especificação e sugira configurações de rate limiting apropriadas.

ESPECIFICAÇÃO:
{spec}

Retorne um JSON com:
{{
    "requests_per_second": numero_ou_null,
    "requests_per_minute": numero_ou_null,
    "requests_per_hour": numero_ou_null,
    "concurrent_requests": numero_ou_null,
    "reasoning": "breve explicação"
}}

Se não houver informações explícitas, sugira valores conservadores baseados
no tipo de API (pública, empresarial, etc).

Se não for possível determinar, retorne todos como null.

