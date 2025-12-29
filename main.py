"""
Main Application: Verssione AI Platform

Entry point da aplicação com Design Patterns:
- Dependency Injection
- Factory Pattern
- Processor Pattern (Template Method)
- Composite Pattern
- Strategy Pattern
"""
from contextlib import asynccontextmanager
from typing import AsyncGenerator
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers import api_router
from app.configs.settings import settings, llm_settings

# Configurar logging
logging.basicConfig(
    level=getattr(logging, settings.log_level, logging.INFO),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def _check_qdrant_connectivity() -> None:
    """Verifica se o Qdrant está disponível e acessível."""
    from app.configs.settings import qdrant_settings
    from qdrant_client import QdrantClient

    try:
        logger.info("🔍 Verificando conectividade com Qdrant...")

        # Criar cliente temporário para teste
        client = QdrantClient(
            url=qdrant_settings.qdrant_url,
            api_key=qdrant_settings.qdrant_api_key,
            timeout=5.0  # Timeout de 5 segundos
        )

        # Verificar se conseguimos listar coleções (isso já testa a conectividade)
        collections = client.get_collections()
        logger.info("✅ Qdrant está saudável e acessível")
        logger.info("📊 Qdrant possui %d coleções", len(collections.collections))

        # Verificar se a coleção padrão existe, se não, criar
        collection_names = [col.name for col in collections.collections]
        if qdrant_settings.qdrant_collection_name not in collection_names:
            logger.info("📝 Criando coleção padrão: %s", qdrant_settings.qdrant_collection_name)
            from qdrant_client.models import Distance, VectorParams
            from app.implementations.embedding_providers.openai_provider import OpenAIEmbeddingProvider

            # Obter dimensões do embedding provider
            embedding_provider = OpenAIEmbeddingProvider(
                api_key=qdrant_settings.qdrant_api_key or "",
                model="text-embedding-ada-002" if qdrant_settings.qdrant_vector_size == 1536 else "text-embedding-3-small"
            )

            client.create_collection(
                collection_name=qdrant_settings.qdrant_collection_name,
                vectors_config=VectorParams(
                    size=embedding_provider.get_dimensions(),
                    distance=Distance.COSINE,
                ),
            )
            logger.info("✅ Coleção '%s' criada com sucesso", qdrant_settings.qdrant_collection_name)
        else:
            logger.info("✅ Coleção '%s' já existe", qdrant_settings.qdrant_collection_name)

        logger.info("🎉 Qdrant está pronto para uso!")

    except Exception as e:
        logger.error("❌ Erro ao conectar com Qdrant: %s", e)
        logger.error("💡 Certifique-se de que o Qdrant está rodando: docker-compose up qdrant")
        logger.warning("⚠️  A API funcionará, mas operações de vector store estarão indisponíveis")
        # Não levantamos exceção para não impedir o startup da API


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator:
    """Gerencia ciclo de vida da aplicação."""
    logger.info("🚀 Verssione AI Platform iniciando...")
    logger.info("🔧 LLM Provider: %s", llm_settings.llm_provider)

    # Verificar conectividade com Qdrant
    await _check_qdrant_connectivity()

    yield
    logger.info("🛑 Verssione AI Platform encerrando...")


def create_app() -> FastAPI:
    """Factory para criar aplicação FastAPI."""

    fastapi_app = FastAPI(
        title=settings.api_title,
        version=settings.api_version,
        description="""
        API para importação e transformação semântica de APIs REST.
        """,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc"
    )

    # CORS
    fastapi_app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Registrar routers
    fastapi_app.include_router(api_router)

    # Health check
    @fastapi_app.get("/health", tags=["System"])
    async def health_check():
        """Health check endpoint."""
        return {
            "status": "healthy",
            "version": settings.api_version,
            "llm_provider": llm_settings.llm_provider
        }

    # Root endpoint
    @fastapi_app.get("/", tags=["System"])
    async def root():
        """Bem-vindo à Verssione AI Platform."""
        return {
            "message": "Verssione AI Platform v1.0",
            "documentation": "/docs"
        }

    return fastapi_app


# Instância da aplicação
app = create_app()


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
        log_level=settings.log_level.lower()
    )

