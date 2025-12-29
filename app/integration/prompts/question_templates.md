# Question Templates

Templates para perguntas de clarificação de campos.

## display_name

Qual é o **nome** dessa integração?

_Exemplo: ContaAzul, Omie, Pipedrive_

## description

Me dê uma **breve descrição** do que essa integração faz.

_Exemplo: Sistema de gestão financeira para pequenas empresas_

## base_url

Qual é a **URL base** da API?

_Exemplo: https://api.contaazul.com/v1_

## auth_mode

Qual tipo de **autenticação** essa API usa?

1. **API Key** - Chave de API no header ou query
2. **OAuth2** - Fluxo de autorização com tokens
3. **Bearer Token** - Token JWT no header Authorization
4. **Basic Auth** - Usuário e senha em Base64
5. **Nenhuma** - API pública sem autenticação

_Digite o número ou o nome_

## auth_params

Para a autenticação configurada, preciso saber:

- **Nome do parâmetro** (ex: X-API-Key, Authorization)
- **Onde enviar** (header, query, body)

_Exemplo: X-API-Key no header_

## categories

Em quais **categorias** essa API se encaixa?

_Exemplos: finance, erp, crm, marketing, analytics, ecommerce_

_Separe por vírgula se for mais de uma_
