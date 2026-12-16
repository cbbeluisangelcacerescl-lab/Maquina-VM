"""Punto de entrada FastAPI del Gateway UNIFRANZ."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.clients.zabbix import AsyncZabbixClient
from app.core.config import get_settings
from app.services.status_cache import StatusCacheService


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    zabbix_client = AsyncZabbixClient(settings)
    status_cache = StatusCacheService(settings, zabbix_client)
    app.state.status_cache = status_cache
    status_cache.start_background_worker()
    try:
        yield
    finally:
        await status_cache.close()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Gateway BFF cacheado en Redis, enrutador de alertas Discord y generador de reportes SLA para UNIFRANZ.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )
    app.include_router(router)
    return app


app = create_app()
