"""FastAPI application entrypoint for ReelForge AI."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Ensure repository root is importable for `engine` and `providers` packages
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.api.research_routes import research_router
from app.api.routes import router as api_router
from app.api.script_routes import script_router
from app.api.storyboard_routes import storyboard_router
from app.api.voice_routes import voice_router
from app.core.config import settings
from app.database.session import init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize SQLite tables and default seed data on startup."""
    init_db()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Local-first AI-assisted short-form video creation platform.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix="/api")
    app.include_router(research_router, prefix="/api")
    app.include_router(script_router, prefix="/api")
    app.include_router(voice_router, prefix="/api")
    app.include_router(storyboard_router, prefix="/api")
    return app


app = create_app()
