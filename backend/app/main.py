"""FastAPI application factory, lifespan, CORS, security headers, and v1 routers."""
from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import api_v1_router
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.core.logging import logger
from app.db.base import Base
import app.db.session as db_session
from app.seed.seed_data import seed_database


@asynccontextmanager
async def lifespan(_: FastAPI):
    for w in settings.config_warnings:
        logger.warning(w)
    Base.metadata.create_all(bind=db_session.engine)
    if settings.DEMO_MODE:
        with db_session.SessionLocal() as db:
            seed_database(db)
            vec = db_session.detect_vector_support(db)
            logger.info(f"DealMind AI started ({vec['status_message']}, ai_provider={settings.AI_PROVIDER})")
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="DealMind AI",
        version="2.0.0",
        description="Self-learning deal intelligence agent (local deterministic & Azure AI Foundry ready).",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    register_exception_handlers(app)
    app.include_router(api_v1_router)

    @app.get("/health")
    def root_health():
        with db_session.SessionLocal() as db:
            vec = db_session.detect_vector_support(db)
        return {
            "status": "ok",
            "ai_mode": "local-deterministic" if settings.AI_PROVIDER == "local" else settings.AI_PROVIDER,
            "database_backend": vec["database_backend"],
            "vector_search_enabled": vec["vector_search_enabled"],
        }

    return app


app = create_app()
