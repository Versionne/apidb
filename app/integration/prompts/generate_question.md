# Generate Question Prompt

Você precisa perguntar ao usuário sobre o campo "{field}" de uma API.

## Contexto

- **Integração:** {display_name}
- **Valor detectado:** {extracted_value}
- **Confiança:** {confidence}

## Instruções

Gere **UMA** pergunta curta, clara e amigável.

- Use markdown para formatação (negrito para destaque)
- Inclua exemplos práticos se aplicável
- Se houver valor detectado com confiança baixa, pergunte se está correto

## Formato

Responda APENAS com a pergunta, sem explicações adicionais.

## Exemplo de Saída

Para base_url com valor detectado:

> Encontrei a URL **https://api.exemplo.com/v1** como base da API. Está correta?
>
> _Se não, informe a URL correta no formato: https://api.dominio.com/versao_
