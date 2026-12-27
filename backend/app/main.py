"""FastAPI application entrypoint for Trace."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_router
from app.core.config import settings
from app.core.database import init_db
from app.services.seed import seed_all_default_scenarios


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize relational schema and idempotently seed synthetic demo scenarios on startup."""
    init_db()
    try:
        seed_all_default_scenarios(force=False)
    except Exception:
        # Never block API startup if scenarios fail to pre-seed in custom environments
        pass
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Intelligent Cybercrime Investigation and Digital Evidence Correlation Engine",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router)
    return app


app = create_app()
