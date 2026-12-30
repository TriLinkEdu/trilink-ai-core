import logging
from contextlib import asynccontextmanager
import psycopg2.errors
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from config.settings import Settings
from core.exceptions import ContentGenerationError
from config.plugin_registry import get_registry
from infrastructure.db.postgres import init_pool, connection
from infrastructure.db.mongo import init_mongo
from api.routes import mastery, recommendations, learning_path, content, chat, analytics, ingestion
from api.auth import require_api_key

logger = logging.getLogger(__name__)


def assert_production_config(settings: Settings) -> None:
    if settings.ENVIRONMENT.lower() == "production" and len(settings.INTERNAL_API_KEY) < 24:
        raise RuntimeError("INTERNAL_API_KEY of at least 24 characters is required in production")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    assert_production_config(settings)
    init_pool(settings.POSTGRES_URL)
    init_mongo(settings.MONGO_URL)
    app.state.registry = get_registry()
    yield


def _cors_origins() -> list[str]:
    import os
    return [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]


def create_app() -> FastAPI:
    app = FastAPI(title="TriLink AI Engine", version="1.0.0", lifespan=lifespan)

    origins = _cors_origins()
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.exception_handler(psycopg2.errors.ForeignKeyViolation)
    async def unknown_reference(_request: Request, _exc: Exception):
        return JSONResponse(status_code=404, content={"detail": "Unknown student, topic or subject"})

    @app.exception_handler(psycopg2.errors.InvalidTextRepresentation)
    async def malformed_id(_request: Request, _exc: Exception):
        return JSONResponse(status_code=422, content={"detail": "Malformed identifier"})

    @app.exception_handler(ContentGenerationError)
    async def generation_unavailable(_request: Request, exc: Exception):
        logger.error("LLM generation failed: %s", exc)
        return JSONResponse(status_code=503, content={"detail": "The AI tutor is temporarily unavailable"})

    # Health check — no auth (load balancer / Docker healthcheck)
    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/health/ready")
    def ready():
        try:
            with connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
        except Exception:
            raise HTTPException(status_code=503, detail="Database is unreachable")
        return {"status": "ok", "database": "up"}

    # All AI routes — protected by API key
    auth = [Depends(require_api_key)]
    app.include_router(mastery.router,         prefix="/api/ai", dependencies=auth)
    app.include_router(recommendations.router, prefix="/api/ai", dependencies=auth)
    app.include_router(learning_path.router,   prefix="/api/ai", dependencies=auth)
    app.include_router(content.router,         prefix="/api/ai", dependencies=auth)
    app.include_router(chat.router,            prefix="/api/ai", dependencies=auth)
    app.include_router(analytics.router,       prefix="/api/ai", dependencies=auth)
    app.include_router(ingestion.router,       prefix="/api/ai", dependencies=auth)

    return app


app = create_app()
