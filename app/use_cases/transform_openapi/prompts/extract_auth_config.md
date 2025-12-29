Analise a especificação OpenAPI e identifique o método de autenticação.

ESPECIFICAÇÃO COMPLETA:
{spec}

Retorne um JSON com:
{{
    "auth_mode": "apikey|oauth2|basic|bearer|none",
    "auth_params": {{
        "campo1": "Label do Campo 1",
        "campo2": "Label do Campo 2"
    }},
    "auth_in": "header|query|body",
    "details": {{
        "location": "header|query|cookie",
        "param_name": "nome_do_parametro",
        "scheme": "Bearer|Basic|...",
        "oauth_flow": "authorization_code|client_credentials|..."
    }}
}}

**Instruções importantes:**

1. **auth_params**: Dicionário com os campos de credenciais que o usuário precisa fornecer
   - Para API Key simples: {{"api_key": "API Key"}} ou {{"token": "Token"}}
   - Para múltiplos campos: {{"app_key": "App Key", "app_secret": "App Secret"}}
   - Para OAuth2: geralmente vazio: {{}}
   - Para Basic: {{"username": "Username", "password": "Password"}}
   - Para Bearer: {{"token": "Bearer Token"}}

2. **auth_in**: Onde as credenciais devem ser enviadas
   - "header": Credenciais no cabeçalho HTTP (padrão para API Key e Bearer)
   - "query": Credenciais como parâmetros de URL
   - "body": Credenciais no corpo da requisição (comum em APIs SOAP/RPC)

3. **details.param_name**: Nome do parâmetro usado pela API
   - Para header: "Authorization", "X-API-Key", "X-Auth-Token", etc.
   - Para query: "api_key", "token", "access_token", etc.
   - Para body: nome do campo no JSON/XML

**Exemplos:**

API Key simples no header:
{{
    "auth_mode": "apikey",
    "auth_params": {{"api_key": "API Key"}},
    "auth_in": "header",
    "details": {{
        "location": "header",
        "param_name": "X-API-Key",
        "scheme": null,
        "oauth_flow": null
    }}
}}

API Key com múltiplos campos no body:
{{
    "auth_mode": "apikey",
    "auth_params": {{
        "app_key": "App Key",
        "app_secret": "App Secret"
    }},
    "auth_in": "body",
    "details": {{
        "location": "body",
        "param_name": null,
        "scheme": null,
        "oauth_flow": null
    }}
}}

Bearer Token:
{{
    "auth_mode": "bearer",
    "auth_params": {{"token": "Bearer Token"}},
    "auth_in": "header",
    "details": {{
        "location": "header",
        "param_name": "Authorization",
        "scheme": "Bearer",
        "oauth_flow": null
    }}
}}

OAuth2:
{{
    "auth_mode": "oauth2",
    "auth_params": {{}},
    "auth_in": "header",
    "authorization_url": "https://auth.example.com/oauth/authorize",
    "token_url": "https://auth.example.com/oauth/token",
    "scope_separator": " ",
    "authorization_params": {{
        "response_type": "code"
    }},
    "token_params": {{
        "grant_type": "authorization_code"
    }},
    "refresh_params": {{
        "grant_type": "refresh_token"
    }},
    "token_response": {{
        "token": "access_token",
        "token_expiration": "expires_in",
        "token_expiration_strategy": "expireIn"
    }},
    "disable_pkce": false,
    "details": {{
        "location": "header",
        "param_name": "Authorization",
        "scheme": "Bearer",
        "oauth_flow": "authorization_code"
    }}
}}

**Importante para OAuth2:**
- Extraia `authorization_url` e `token_url` de `securitySchemes.flows.authorizationCode` ou `flows.implicit`
- Se `refreshUrl` existir, adicione em `token_url` também
- `scope_separator` geralmente é " " (espaço) ou ","
- `authorization_params` deve incluir `response_type: code` para authorizationCode flow
- `token_params` deve incluir `grant_type: authorization_code`
- `refresh_params` deve incluir `grant_type: refresh_token`
- `token_response` mapeia os campos do token: `access_token`, `expires_in`, etc.
- `disable_pkce`: false por padrão (PKCE é recomendado para segurança)

Sem autenticação:
{{
    "auth_mode": "none",
    "auth_params": {{}},
    "auth_in": null,
    "details": {{
        "location": null,
        "param_name": null,
        "scheme": null,
        "oauth_flow": null
    }}
}}

Analise seções: securitySchemes, security, components.securitySchemes
Para OAuth2, extraia TODAS as URLs e configurações dos flows!

