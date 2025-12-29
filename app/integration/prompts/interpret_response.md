# Interpret Response Prompt

Interprete a resposta do usuário sobre o campo "{field}".

## Contexto

**Pergunta feita:** {question}

**Resposta do usuário:** {user_response}

## Formato de Resposta

Retorne JSON:

```json
{
    "value": "valor extraído da resposta",
    "understood": true,
    "needs_followup": false,
    "followup_question": null
}
```

## Campos

- **value**: O valor extraído/interpretado da resposta do usuário
- **understood**: `true` se a resposta foi compreendida, `false` caso contrário
- **needs_followup**: `true` se precisamos de mais informações
- **followup_question**: Pergunta adicional se `needs_followup=true`

## Exemplos

### Resposta clara
```json
{
    "value": "https://api.exemplo.com/v1",
    "understood": true,
    "needs_followup": false,
    "followup_question": null
}
```

### Resposta ambígua
```json
{
    "value": null,
    "understood": false,
    "needs_followup": true,
    "followup_question": "Pode esclarecer melhor? Preciso da URL completa da API."
}
```
