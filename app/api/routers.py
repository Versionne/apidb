"""
Routers Aggregator

Agrega todos os routers da API.
"""
from fastapi import APIRouter

from app.api.v1.openapi_import_router import router as openapi_router
from app.api.v1.vector_store_router import router as vector_store_router
from app.api.v1.agent_router import agent_router
from app.api.v1.session_router import session_router
from app.api.v1.async_jobs_router import router as async_jobs_router
from app.api.v1.file_upload_router import router as file_upload_router
from app.api.v1.integration_pipeline_router import router as integration_router

# Router principal que agrega todos os sub-routers
api_router = APIRouter(prefix="/api/v1")

# Registra routers
api_router.include_router(openapi_router)
api_router.include_router(vector_store_router)
api_router.include_router(agent_router)
api_router.include_router(session_router)
api_router.include_router(async_jobs_router)
api_router.include_router(file_upload_router)
api_router.include_router(integration_router)

