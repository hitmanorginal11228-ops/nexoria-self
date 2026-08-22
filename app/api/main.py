from __future__ import annotations

from contextlib import asynccontextmanager

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import auth, diamonds, logs, plugins, sessions
from app.core.config import get_settings
from app.core.logging import get_logger, setup_logging
from app.database.base import init_models
from app.modules import base as modules_base  # noqa: F401  (side effect: nothing yet)
import app.modules  # noqa: F401  (side effect: registers all built-in plugin modules)
from app.scheduler.engine import scheduler_engine
from app.telegram.client_manager import client_manager

setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logger.info("Starting %s (%s)", settings.app_name, settings.environment)

    if settings.environment == "development":
        await init_models()  # dev convenience only — use Alembic migrations in production

    scheduler_engine.start()
    await scheduler_engine.load_all_enabled()

    yield

    logger.info("Shutting down...")
    scheduler_engine.shutdown()
    await client_manager.disconnect_all()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.environment == "development" else [],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth.router)
    app.include_router(sessions.router)
    app.include_router(plugins.router)
    app.include_router(diamonds.router)
    app.include_router(logs.router)

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    static_dir = Path(__file__).resolve().parent.parent / "dashboard" / "static"
    app.mount("/dashboard", StaticFiles(directory=static_dir, html=True), name="dashboard")

    return app


app = create_app()
