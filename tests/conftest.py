import pytest
from typing import AsyncGenerator, Generator
from fastapi.testclient import TestClient
from fakeredis import FakeAsyncRedis
import asyncio

from app.main import app, cache, router
from app.config import get_settings

# Ensure tests run with asyncio
@pytest.fixture(scope="session")
def event_loop() -> Generator:
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture(autouse=True)
async def setup_cache():
    """Mock the Redis connection with Fakeredis for all tests."""
    cache._pool = FakeAsyncRedis(decode_responses=True)
    cache.caching_enabled = True
    cache._stats = {
        "total_queries": 0,
        "cache_hits": 0,
        "cache_misses": 0,
        "local_routes": 0,
        "cloud_routes": 0,
        "total_latency_ms": 0.0,
    }
    yield
    await cache.flush_all()

@pytest.fixture(autouse=True)
async def setup_router():
    """Ensure the router is initialized once for tests to avoid loading models repeatedly."""
    if not router.is_ready:
        await router.initialize()
    yield

@pytest.fixture
def client() -> TestClient:
    """FastAPI test client."""
    with TestClient(app) as test_client:
        test_client.headers.update({"X-API-Key": "aegis-default-secret-key"})
        yield test_client

@pytest.fixture
def settings():
    """Access to application settings."""
    return get_settings()
