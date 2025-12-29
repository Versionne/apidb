# Makefile para Verssione AI Platform

.PHONY: help install dev-install install-llm run test lint format type-check clean docker-build docker-up docker-down

help:
	@echo "Comandos disponíveis:"
	@echo ""
	@echo "Instalação:"
	@echo "  make install       - Instala dependências de produção"
	@echo "  make dev-install   - Instala dependências de desenvolvimento"
	@echo "  make install-llm   - Instala LLM providers (Anthropic + OpenAI)"
	@echo ""
	@echo "Execução:"
	@echo "  make run           - Inicia o servidor localmente"
	@echo "  make docker-build  - Constrói imagem Docker"
	@echo "  make docker-up     - Inicia com Docker Compose"
	@echo "  make docker-down   - Para containers Docker"
	@echo ""
	@echo "Qualidade:"
	@echo "  make test          - Executa testes"
	@echo "  make test-cov      - Executa testes com cobertura"
	@echo "  make lint          - Executa linting"
	@echo "  make format        - Formata código"
	@echo "  make type-check    - Verifica tipos"
	@echo "  make quality       - Executa format + lint + type-check"
	@echo ""
	@echo "Utilitários:"
	@echo "  make clean         - Remove arquivos temporários"

install:
	pip install -r requirements.txt

dev-install:
	pip install -r requirements-dev.txt

install-llm:
	@echo "Instalando LLM providers..."
	pip install anthropic==0.18.1 openai==1.12.0 tiktoken==0.6.0
	@echo "✅ LLM providers instalados!"

run:
	uvicorn src.main:app --reload --host 0.0.0.0 --port 8000

docker-build:
	docker-compose build

docker-up:
	docker-compose up -d
	@echo "✅ Platform iniciada em http://localhost:8000"
	@echo "📚 Docs em http://localhost:8000/docs"

docker-down:
	docker-compose down

test:
	pytest -v

test-cov:
	pytest --cov=src --cov-report=term-missing --cov-report=html

lint:
	ruff check src/

format:
	black src/ tests/ scripts/

type-check:
	mypy src/

quality: format lint type-check
	@echo "✅ Code quality checks completed!"

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	rm -rf .pytest_cache
	rm -rf .mypy_cache
	rm -rf htmlcov
	rm -rf .coverage
	rm -rf dist
	rm -rf build
	@echo "✅ Cleanup completed!"
