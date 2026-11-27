from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes.health import router as health_router
from backend.api.routes.knowledge_base import router as kb_router
from backend.config import get_settings
from database.session import init_db

structlog.configure(
    processors=[
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer(),
    ],
)
logger = structlog.get_logger()
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("starting_up", service=settings.app_name, version=settings.app_version)
    try:
        await init_db()
        logger.info("database_initialized")
    except Exception as exc:
        logger.warning("database_init_failed", error=str(exc))
    yield
    logger.info("shutting_down")


app = FastAPI(
    title=settings.app_name,
    description="Autonomous Red-Team Evaluation & Security Arena",
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(kb_router)
