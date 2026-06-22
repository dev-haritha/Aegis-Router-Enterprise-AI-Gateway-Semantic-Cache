import pytest
from app.main import cache

@pytest.mark.asyncio
async def test_cache_miss():
    """Test that an empty cache returns None for a new query."""
    result = await cache.get_cached_response("What is the capital of France?")
    assert result is None
    assert cache._stats["cache_misses"] == 1

@pytest.mark.asyncio
async def test_cache_hit_exact():
    """Test saving a response and retrieving it with an exact match."""
    query = "What is the capital of France?"
    response = "The capital of France is Paris."
    
    await cache.set_cached_response(
        query=query,
        response=response,
        route="local",
        model="test-model",
        latency_ms=100.0
    )
    
    result = await cache.get_cached_response(query)
    
    assert result is not None
    assert result["response"] == response
    assert result["route"] == "cache"
    assert result["model"] == "test-model"

@pytest.mark.asyncio
async def test_cache_hit_semantic():
    """Test retrieving a response with a semantically similar query."""
    await cache.set_cached_response(
        query="How do I write a for loop in Python?",
        response="Use: for i in range(10): print(i)",
        route="cloud",
        model="gpt-test",
        latency_ms=150.0
    )
    
    # Slightly different wording but same semantic meaning
    similar_query = "How to write a for loop in Python?"
    result = await cache.get_cached_response(similar_query)
    
    assert result is not None
    assert result["response"] == "Use: for i in range(10): print(i)"
    assert result["route"] == "cache"

@pytest.mark.asyncio
async def test_flush_all():
    """Test clearing the cache."""
    await cache.set_cached_response("test", "test response", "local", "model", 10.0)
    keys = await cache.get_all_cached_keys()
    assert len(keys) == 1
    
    await cache.flush_all()
    keys_after = await cache.get_all_cached_keys()
    assert len(keys_after) == 0
