import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from backend.main import app


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_root_health(client):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "ares-backend"
    assert "version" in data
    assert "timestamp" in data


@pytest.mark.asyncio
async def test_api_health(client, monkeypatch):
    async def mock_check_db_connection() -> bool:
        return True

    monkeypatch.setattr(
        "backend.api.routes.health.check_db_connection",
        mock_check_db_connection,
    )

    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert data["service"] == "ares-backend"


@pytest.mark.asyncio
async def test_api_health_degraded(client, monkeypatch):
    async def mock_check_db_connection() -> bool:
        return False

    monkeypatch.setattr(
        "backend.api.routes.health.check_db_connection",
        mock_check_db_connection,
    )

    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "degraded"
    assert data["database"] == "disconnected"
