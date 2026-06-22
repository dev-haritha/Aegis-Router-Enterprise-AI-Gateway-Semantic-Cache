"""
Aegis-Router — Cloud Lane (OpenAI)
Premium inference for complex queries via the OpenAI API.
"""

import logging
from typing import Tuple

from openai import AsyncOpenAI, APIConnectionError, RateLimitError, InternalServerError
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.config import get_settings

logger = logging.getLogger("aegis.lanes.cloud")

# Lazy-initialized client singleton
_client: AsyncOpenAI | None = None


def _get_client() -> AsyncOpenAI:
    """Get or create the async OpenAI client."""
    global _client
    if _client is None:
        settings = get_settings()
        _client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            timeout=60.0,
        )
    return _client


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type((APIConnectionError, RateLimitError, InternalServerError)),
    reraise=True
)
async def generate_cloud(prompt: str) -> Tuple[str, str]:
    """
    Send a prompt to the OpenAI cloud model for inference.

    Returns:
        (response_text, model_name)

    Raises:
        Exception if the API call fails or key is missing.
    """
    settings = get_settings()

    if not settings.openai_api_key:
        raise ValueError(
            "OPENAI_API_KEY is not set. Add it to your .env file or environment."
        )

    client = _get_client()

    logger.info("🟣 Cloud Lane → %s", settings.cloud_model)

    response = await client.chat.completions.create(
        model=settings.cloud_model,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are Aegis, an advanced AI assistant. "
                    "Provide clear, detailed, and accurate responses. "
                    "Format code with proper syntax highlighting when applicable."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.7,
        max_tokens=2048,
    )

    response_text = response.choices[0].message.content.strip()
    model_used = response.model

    # Log token usage for cost tracking
    usage = response.usage
    if usage:
        logger.info(
            "🟣 Cloud Lane complete — %d tokens (prompt: %d, completion: %d)",
            usage.total_tokens,
            usage.prompt_tokens,
            usage.completion_tokens,
        )

    return (response_text, model_used)


def is_configured() -> bool:
    """Check if the OpenAI API key is set."""
    return bool(get_settings().openai_api_key)
