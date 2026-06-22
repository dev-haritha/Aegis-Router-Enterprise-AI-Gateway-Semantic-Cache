import time
from fastapi import Request, HTTPException, Security
from fastapi.security import APIKeyHeader
from typing import Optional

from app.config import get_settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

def verify_api_key(api_key: Optional[str] = Security(api_key_header)) -> str:
    """Validate the provided API Key against the configured Gateway key."""
    settings = get_settings()
    if not api_key or api_key != settings.gateway_api_key:
        raise HTTPException(
            status_code=403, 
            detail="Invalid or missing X-API-Key header"
        )
    return api_key

async def rate_limit_user(request: Request) -> None:
    """
    Limit the number of requests to prevent spam.
    Uses a simple fixed-window token bucket in Redis (60 requests per minute).
    """
    from app.main import cache
    
    if not cache.is_connected:
        return  # Bypass rate limiting if Redis is down

    client_ip = request.client.host if request.client else "unknown"
    
    # We use the current minute as the fixed window
    current_minute = int(time.time() / 60)
    redis_key = f"aegis:ratelimit:{client_ip}:{current_minute}"

    try:
        # Increment request count
        request_count = await cache._pool.incr(redis_key)
        
        # Set expiry for the key to 60 seconds on the first request
        if request_count == 1:
            await cache._pool.expire(redis_key, 60)
            
        if request_count > 60:  # Limit: 60 requests / minute
            raise HTTPException(
                status_code=429,
                detail="Rate limit exceeded. Try again in a minute."
            )
    except HTTPException:
        raise
    except Exception as e:
        # If Redis increment fails for another reason, fail open (allow request)
        import logging
        logging.getLogger("aegis.security").warning(f"Rate limiter error: {e}")
