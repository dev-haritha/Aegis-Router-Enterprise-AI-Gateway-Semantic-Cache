import pytest
from unittest.mock import AsyncMock

@pytest.mark.asyncio
async def test_health_endpoint(client, mocker):
    """Test the /api/health endpoint."""
    # Mock the health checks to simulate healthy dependencies
    mocker.patch("app.lanes.local_lane.health_check", return_value=True)
    mocker.patch("app.lanes.cloud_lane.is_configured", return_value=True)
    
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["redis"] is True
    assert data["ollama"] is True
    assert data["openai_configured"] is True

@pytest.mark.asyncio
async def test_query_gateway_local_route(client, mocker):
    """Test that a simple query is routed locally and returns the mocked response."""
    # Mock the local lane generation
    mock_generate = AsyncMock(return_value=("Mocked local response", "mock-gemma"))
    mocker.patch("app.lanes.local_lane.generate_local", new=mock_generate)
    
    payload = {"prompt": "Hello there!"}
    response = client.post("/api/query", json=payload)
    
    assert response.status_code == 200
    data = response.json()
    assert data["response"] == "Mocked local response"
    assert data["route"] == "local"
    assert data["model"] == "mock-gemma"
    assert data["cached"] is False
    
    # Ensure our mock was called
    mock_generate.assert_called_once_with("Hello there!")

@pytest.mark.asyncio
async def test_query_gateway_cloud_route(client, mocker):
    """Test that a complex query is routed to the cloud and returns the mocked response."""
    # Mock the cloud lane generation
    mock_generate = AsyncMock(return_value=("Mocked cloud response", "mock-gpt-4o"))
    mocker.patch("app.lanes.cloud_lane.generate_cloud", new=mock_generate)
    
    payload = {"prompt": "Write a Python script for a distributed key-value store using asyncio."}
    response = client.post("/api/query", json=payload)
    
    assert response.status_code == 200
    data = response.json()
    assert data["response"] == "Mocked cloud response"
    assert data["route"] == "cloud"
    assert data["model"] == "mock-gpt-4o"
    assert data["cached"] is False
    
    # Ensure our mock was called
    mock_generate.assert_called_once()

@pytest.mark.asyncio
async def test_query_gateway_cache_hit(client, mocker):
    """Test that repeated queries are served from the cache."""
    # Mock the cloud lane generation to return a response the first time
    mock_generate = AsyncMock(return_value=("First time cloud response", "mock-gpt-4o"))
    mocker.patch("app.lanes.cloud_lane.generate_cloud", new=mock_generate)
    
    payload = {"prompt": "Explain the concept of entropy in information theory."}
    
    # First call (Cache miss, calls cloud)
    response1 = client.post("/api/query", json=payload)
    assert response1.status_code == 200
    assert response1.json()["cached"] is False
    assert mock_generate.call_count == 1
    
    # Second call (Cache hit, should not call cloud)
    response2 = client.post("/api/query", json=payload)
    assert response2.status_code == 200
    data = response2.json()
    
    assert data["cached"] is True
    assert data["route"] == "cache"
    assert data["response"] == "First time cloud response"
    
    # Ensure the mock was NOT called a second time
    assert mock_generate.call_count == 1
