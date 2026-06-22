"""
Aegis-Router — Local Edge Lane (Ollama)
Free, offline inference using a local model via the Ollama REST API.
"""

import logging
import httpx
from typing import Tuple

from app.config import get_settings

logger = logging.getLogger("aegis.lanes.local")


async def generate_local(prompt: str) -> Tuple[str, str]:
    """
    Send a prompt to the local Ollama model for inference.

    Returns:
        (response_text, model_name)

    Raises:
        Exception if Ollama is unreachable or returns an error.
    """
    settings = get_settings()
    
    # Pre-check if the model exists and pull if it doesn't
    await _ensure_model_exists(settings)

    url = f"{settings.ollama_base_url}/api/generate"

    payload = {
        "model": settings.ollama_model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.7,
            "num_predict": 1024,
        },
    }

    logger.info("🔵 Local Lane → %s @ %s", settings.ollama_model, settings.ollama_base_url)

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(url, json=payload)
        resp.raise_for_status()
        data = resp.json()

    response_text = data.get("response", "").strip()
    if not response_text:
        raise ValueError("Ollama returned an empty response")

    logger.info("🔵 Local Lane complete — %d chars", len(response_text))
    return (response_text, settings.ollama_model)


async def health_check() -> bool:
    """Ping the Ollama API to verify it's running."""
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{settings.ollama_base_url}/api/tags")
            return resp.status_code == 200
    except Exception:
        return False


async def _ensure_model_exists(settings):
    """Check if the required model is downloaded. If not, auto-pull it."""
    tags_url = f"{settings.ollama_base_url}/api/tags"
    pull_url = f"{settings.ollama_base_url}/api/pull"
    
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(tags_url)
            resp.raise_for_status()
            models = resp.json().get("models", [])
            model_names = [m["name"] for m in models]
            
            # Ollama models usually have tags (like gemma2:2b).
            # If the specific model is not listed, pull it.
            if settings.ollama_model not in model_names and f"{settings.ollama_model}:latest" not in model_names:
                logger.info(f"Model '{settings.ollama_model}' not found locally. Auto-pulling... (this may take a few minutes)")
                # No timeout for pulling, as it downloads gigabytes of data
                async with httpx.AsyncClient(timeout=None) as pull_client:
                    pull_resp = await pull_client.post(pull_url, json={"name": settings.ollama_model, "stream": False})
                    pull_resp.raise_for_status()
                    logger.info(f"Successfully pulled '{settings.ollama_model}'.")
    except Exception as e:
        logger.warning(f"Failed to check or auto-pull model: {e}")
