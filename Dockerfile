# Dockerfile para Verssione AI Platform

FROM python:3.11-slim

WORKDIR /app

# Instala dependências do sistema (incluindo deps do Playwright/Chromium)
RUN apt-get update && apt-get install -y \
    curl \
    # Dependências do Playwright/Chromium
    libnss3 \
    libnspr4 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libxkbcommon0 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxrandr2 \
    libgbm1 \
    libasound2 \
    libpango-1.0-0 \
    libcairo2 \
    && rm -rf /var/lib/apt/lists/*

# Copia arquivos de dependências
COPY requirements.txt .

# Instala dependências Python base
RUN pip install --no-cache-dir -r requirements.txt

# Instala MCP e suas dependências necessárias
RUN pip install --no-cache-dir jsonschema anyio && \
    pip install --no-cache-dir mcp

# Instala browsers do Playwright (apenas Chromium para reduzir tamanho)
RUN playwright install chromium

# Copia código fonte
COPY app/ ./app/
COPY main.py ./
COPY run_mcp_server.py ./
COPY docker-entrypoint.sh ./

# Torna entrypoint executável
RUN chmod +x docker-entrypoint.sh

# Expõe porta
EXPOSE 8000

# Variáveis de ambiente
ENV PYTHONUNBUFFERED=1
ENV HOST=0.0.0.0
ENV PORT=8000
ENV ENABLE_MCP_SERVER=false

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Comando para iniciar (Clean Code + DDD + Design Patterns)
ENTRYPOINT ["./docker-entrypoint.sh"]
