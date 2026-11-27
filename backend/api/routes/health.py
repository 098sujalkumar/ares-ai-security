from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import get_settings
from database.session import check_db_connection, get_db

router = APIRouter(tags=["health"])
settings = get_settings()


class HealthResponse(BaseModel):
    status: str
    service: str = "ares-backend"
    version: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class DetailedHealthResponse(HealthResponse):
    database: str


@router.get("/health", response_model=HealthResponse)
async def root_health() -> HealthResponse:
    return HealthResponse(status="ok", version=settings.app_version)


@router.get("/api/v1/health", response_model=DetailedHealthResponse)
async def api_health(db: AsyncSession = Depends(get_db)) -> DetailedHealthResponse:
    db_ok = await check_db_connection()
    return DetailedHealthResponse(
        status="ok" if db_ok else "degraded",
        version=settings.app_version,
        database="connected" if db_ok else "disconnected",
    )
