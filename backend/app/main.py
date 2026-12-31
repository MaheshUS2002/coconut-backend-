"""FastAPI application factory and router registration."""

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers import (
    admin_labours,
    assistant,
    auth,
    coconut,
    farms,
    health,
    labour_portal,
    responsibilities,
    vehicles,
)
from app.core.config import settings
from app.core.database import initialize_database
from app.core.exceptions import register_exception_handlers


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize database schema on application startup."""
    initialize_database()
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    application = FastAPI(
        title=settings.APP_TITLE,
        version=settings.APP_VERSION,
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)

    application.include_router(health.router)
    application.include_router(auth.router)
    application.include_router(admin_labours.router)
    application.include_router(labour_portal.router)
    application.include_router(farms.router)
    application.include_router(vehicles.router)
    application.include_router(coconut.router)
    application.include_router(responsibilities.router)
    application.include_router(assistant.router)

    return application


app = create_app()
