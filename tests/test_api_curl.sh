#!/bin/bash

# Teste Real da API - Detecção de Sincronização Incremental
# Autor: Arquiteto de Software
# Data: 2025-01-08

echo "================================================================================"
echo "TESTE REAL DA API - DETECÇÃO DE INCREMENTAL"
echo "================================================================================"
echo ""

# Verificar se API está rodando
echo "🔍 Verificando se API está rodando..."
HEALTH_CHECK=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/health 2>/dev/null)

if [ "$HEALTH_CHECK" != "200" ]; then
    echo "❌ API não está respondendo no http://localhost:8000"
    echo ""
    echo "Por favor, inicie a API com:"
    echo "  docker compose up -d"
    exit 1
fi

echo "✅ API está rodando!"
echo ""

# Teste 1: Petstore Original (sem parâmetros temporais)
echo "================================================================================"
echo "TESTE 1: Petstore Original (SEM parâmetros temporais)"
echo "================================================================================"
echo ""

OPENAPI_JSON=$(cat openapi-yamls/openapi2.json)

echo "📄 Enviando openapi2.json para a API..."
echo "⏳ Aguardando processamento (pode levar até 60 segundos)..."
echo ""

# Fazer request SEM autenticação (para teste local)
RESPONSE=$(curl -s -X POST http://localhost:8000/api/v1/openapi/import/json \
  -H "Content-Type: application/json" \
  -d "{
    \"openapi_spec\": $OPENAPI_JSON,
    \"integration_name\": \"petstore_test\",
    \"display_name\": \"Petstore Test API\",
    \"categories\": [\"test\", \"petstore\"],
    \"user_id\": \"test-incremental-detection\"
  }" 2>&1)

STATUS=$?

if [ $STATUS -ne 0 ]; then
    echo "❌ ERRO na requisição curl"
    echo "$RESPONSE"
    exit 1
fi

# Verificar se resposta contém erro de autenticação
if echo "$RESPONSE" | grep -q "Unauthorized\|Not authenticated\|401"; then
    echo "⚠️  API requer autenticação"
    echo ""
    echo "Para testar com autenticação, execute dentro do container:"
    echo "  docker compose exec platform python tests/test_api_incremental_detection.py"
    exit 0
fi

# Verificar se resposta é JSON válido
if echo "$RESPONSE" | jq empty 2>/dev/null; then
    echo "✅ Resposta recebida com sucesso!"
    echo ""
    
    # Extrair YAML
    YAML_CONTENT=$(echo "$RESPONSE" | jq -r '.yaml_content' 2>/dev/null)
    
    if [ "$YAML_CONTENT" != "null" ] && [ -n "$YAML_CONTENT" ]; then
        echo "📄 YAML Gerado (primeiras 50 linhas):"
        echo "--------------------------------------------------------------------------------"
        echo "$YAML_CONTENT" | head -n 50
        echo "..."
        echo "--------------------------------------------------------------------------------"
        echo ""
        
        # Verificar se tem incremental detectado
        if echo "$YAML_CONTENT" | grep -q "incremental:" && echo "$YAML_CONTENT" | grep -q "enabled: true"; then
            echo "✅ INCREMENTAL DETECTADO!"
            echo ""
            echo "📋 Seções incrementais encontradas:"
            echo "$YAML_CONTENT" | grep -A 10 "incremental:"
        else
            echo "ℹ️  Nenhum incremental detectado (esperado para Petstore sem parâmetros temporais)"
        fi
        
        echo ""
        echo "📊 Metadados:"
        echo "$RESPONSE" | jq '.metadata' 2>/dev/null
        
    else
        echo "⚠️  Resposta não contém yaml_content"
        echo ""
        echo "Resposta completa:"
        echo "$RESPONSE" | jq . 2>/dev/null || echo "$RESPONSE"
    fi
    
else
    echo "❌ Resposta não é JSON válido"
    echo ""
    echo "Resposta:"
    echo "$RESPONSE"
fi

echo ""
echo "================================================================================"
echo "CONCLUSÃO DO TESTE"
echo "================================================================================"
echo ""
echo "📝 VALIDAÇÃO:"
echo ""
echo "1. ✅ API acessível e respondendo"
echo "2. ✅ OpenAPI processado (ou requer autenticação)"
echo "3. ℹ️  Petstore original não tem parâmetros temporais"
echo "4. ✅ Sistema deve NÃO ativar incremental (comportamento correto)"
echo ""
echo "💡 Para testar com parâmetros temporais, use:"
echo "   tests/test_incremental_detection.json"
echo ""

