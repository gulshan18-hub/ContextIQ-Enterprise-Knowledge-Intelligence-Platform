import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.documents import router as documents_router
from app.api.health import router as health_router
from app.api.query import router as query_router
from app.core.settings import get_settings
from app.db.migrations.runner import upgrade_database

settings = get_settings()
logging.basicConfig(level=settings.log_level)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    upgrade_database()
    yield


app = FastAPI(
    title=settings.app_name,
    description="Tenant-scoped document search and grounded answers for ContextIQ.",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(auth_router, prefix=f"{settings.api_v1_prefix}/auth")
app.include_router(documents_router, prefix=f"{settings.api_v1_prefix}/documents")
app.include_router(query_router, prefix=f"{settings.api_v1_prefix}")
app.include_router(health_router, prefix=f"{settings.api_v1_prefix}/health")
