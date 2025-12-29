#!/bin/bash
set -e

echo "🚀 Verssione AI Platform - Docker Entrypoint"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Se foi passado um comando, executa ele diretamente (para workers)
if [ "$#" -gt 0 ]; then
    echo "🔧 Executando comando: $@"
    exec "$@"
fi

# Verificar se MCP Server está habilitado
if [ "$ENABLE_MCP_SERVER" = "true" ]; then
    echo "✅ MCP Server: ENABLED"
    echo "📡 Starting both FastAPI and MCP Server..."
    echo ""
    
    # Iniciar MCP Server em background
    python run_mcp_server.py &
    MCP_PID=$!
    echo "🔌 MCP Server started (PID: $MCP_PID)"
    
    # Função para cleanup ao encerrar
    cleanup() {
        echo ""
        echo "🛑 Shutting down..."
        kill $MCP_PID 2>/dev/null || true
        exit 0
    }
    
    trap cleanup SIGTERM SIGINT
    
    # Iniciar FastAPI (foreground)
    echo "🌐 Starting FastAPI..."
    exec uvicorn main:app --host 0.0.0.0 --port 8000 --reload
    
else
    echo "⚠️  MCP Server: DISABLED"
    echo "🌐 Starting FastAPI only..."
    echo ""
    
    # Iniciar apenas FastAPI
    exec uvicorn main:app --host 0.0.0.0 --port 8000 --reload
fi
