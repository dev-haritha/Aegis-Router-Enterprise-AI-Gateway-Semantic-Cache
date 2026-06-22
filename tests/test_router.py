import pytest
from app.main import router

@pytest.mark.asyncio
async def test_router_is_ready():
    """Ensure router initializes and loads the embedding model."""
    assert router.is_ready is True
    assert router._model is not None

@pytest.mark.asyncio
async def test_classify_simple_intent():
    """Test that a simple greeting is classified as 'local'."""
    route, confidence = router.classify("Hello, how are you?")
    assert route == "local"
    assert confidence > 0.5  # Should have a decent confidence score

@pytest.mark.asyncio
async def test_classify_complex_intent():
    """Test that a complex technical request is classified as 'cloud'."""
    route, confidence = router.classify("write a Python implementation of quick sort with detailed comments")
    assert route == "cloud"
    assert confidence > 0.3

@pytest.mark.asyncio
async def test_classify_fallback_not_ready(mocker):
    """Test that it defaults to cloud if the router isn't loaded."""
    mocker.patch.object(router, "_ready", False)
    route, confidence = router.classify("Any prompt")
    assert route == "cloud"
    assert confidence == 0.0
