"""
Aegis-Router — FastAPI Gateway Server
Wires the full 5-step pipeline: Receive → Cache → Route → Execute → Remember
"""

import time
import logging
from contextlib import asynccontextmanager
from typing import List, Dict

from fastapi import FastAPI, HTTPException, Query, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import get_settings
from app.models import (
    QueryRequest,
    QueryResponse,
    HealthStatus,
    CacheStats,
    RouteType,
    QueryTrace,
    GatewayConfig
)
from app.cache import CacheLayer
from app.router import SemanticRouter
from app.lanes import local_lane, cloud_lane
from app.security import verify_api_key, rate_limit_user

# ── Logging ─────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(name)-18s │ %(levelname)-7s │ %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("aegis.gateway")

# ── Shared State ────────────────────────────────────────────────
cache = CacheLayer()
router = SemanticRouter()


# ── Lifespan (startup / shutdown) ───────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize infrastructure on startup, clean up on shutdown."""
    settings = get_settings()

    logger.info("═" * 60)
    logger.info("  🛡️  AEGIS-ROUTER v%s  —  Starting Up", getattr(settings, "app_version", "1.0.0"))
    logger.info("═" * 60)

    # 1. Connect Redis
    await cache.connect()

    # 2. Initialize Semantic Router (loads ML model)
    await router.initialize()

    # Sync runtime control toggle with settings fallback state safely via getattr
    cache.caching_enabled = getattr(settings, "caching_enabled", True)

    # 3. Check Lane Heartbeats
    ollama_ok = await local_lane.health_check()
    logger.info("Ollama:  %s", "✅ Online" if ollama_ok else "⚠️  Offline")
    logger.info("OpenAI:  %s", "✅ Key set" if cloud_lane.is_configured() else "⚠️  No key")
    logger.info("Redis:   %s", "✅ Connected" if cache.is_connected else "⚠️  Offline")
    logger.info("Router:  %s", "✅ Ready" if router.is_ready else "⚠️  Not loaded")

    logger.info("═" * 60)
    logger.info("  🚀  Gateway ready at http://localhost:8000")
    logger.info("═" * 60)

    yield  # ── Server is running ──

    # Shutdown
    logger.info("Shutting down Aegis-Router...")
    await cache.disconnect()


# ── FastAPI App ─────────────────────────────────────────────────
app = FastAPI(
    title="Aegis-Router",
    description="Enterprise AI Gateway Router & Semantic Caching Layer",
    version=getattr(get_settings(), "app_version", "1.0.0"),
    lifespan=lifespan,
)

# Cross-Origin Resource Isolation Hooks
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Main Gateway Endpoint ──────────────────────────────────────
@app.post("/api/query", response_model=QueryResponse, dependencies=[Depends(verify_api_key), Depends(rate_limit_user)])
async def query_gateway(request: QueryRequest):
    """
    The 5-Step Pipeline:
    1. Receive prompt
    2. Cache Check — hash lookup in Redis
    3. Brain Routing — semantic intent classification
    4. Execution — dispatch to local or cloud lane
    5. Remembering — store result in cache
    """
    start_total = time.perf_counter()
    prompt = request.prompt

    # Timing metrics trace initialization
    cache_check_ms = 0.0
    routing_ms = 0.0
    inference_ms = 0.0
    remembering_ms = 0.0

    # ── Step 2: Cache Check ─────────────────────────────────────
    cache_start = time.perf_counter()
    cached = await cache.get_cached_response(prompt)
    cache_check_ms = (time.perf_counter() - cache_start) * 1000

    if cached and cache.caching_enabled:
        elapsed = (time.perf_counter() - start_total) * 1000
        cache.record_query("cache", elapsed, prompt=prompt, response=cached["response"])
        logger.info(
            "⚡ CACHE HIT — %.2fms | %s",
            elapsed,
            prompt[:60],
        )
        return QueryResponse(
            response=cached["response"],
            route=RouteType.CACHE,
            model="cache",
            latency_ms=round(elapsed, 2),
            confidence=1.0,
            cached=True,
            trace=QueryTrace(
                cache_check_ms=round(cache_check_ms, 2),
                routing_ms=0.0,
                inference_ms=0.0,
                remembering_ms=0.0,
                total_ms=round(elapsed, 2)
            ),
        )

    # ── Step 3: Brain Routing ───────────────────────────────────
    routing_start = time.perf_counter()
    route, confidence = router.classify(prompt)
    routing_ms = (time.perf_counter() - routing_start) * 1000
    
    logger.info(
        "🧠 Route: %s (confidence: %.4f) | %s",
        route.upper(),
        confidence,
        prompt[:60],
    )

    # ── Step 4: Execution ───────────────────────────────────────
    response_text = ""
    model_used = ""
    inference_start = time.perf_counter()

    try:
        if route == "local":
            try:
                response_text, model_used = await local_lane.generate_local(prompt)
            except Exception as e:
                # Auto-escalate to cloud if Ollama fails
                logger.warning("⚠️  Local lane failed (%s) — escalating to cloud", e)
                route = "cloud"
                response_text, model_used = await cloud_lane.generate_cloud(prompt)
        else:  # cloud
            response_text, model_used = await cloud_lane.generate_cloud(prompt)

    except Exception as e:
        elapsed = (time.perf_counter() - start_total) * 1000
        logger.error("❌ Execution failed: %s", e)
        raise HTTPException(
            status_code=503,
            detail=f"All inference lanes failed: {str(e)}",
        )

    inference_ms = (time.perf_counter() - inference_start) * 1000

    # ── Step 5: Remembering ─────────────────────────────────────
    remembering_start = time.perf_counter()
    if cache.caching_enabled:
        await cache.set_cached_response(
            query=prompt,
            response=response_text,
            route=route,
            model=model_used,
            latency_ms=inference_ms,
        )
    remembering_ms = (time.perf_counter() - remembering_start) * 1000
    
    elapsed = (time.perf_counter() - start_total) * 1000
    cache.record_query(route, elapsed, prompt=prompt, response=response_text)

    logger.info(
        "✅ %s complete — %.0fms | model: %s | %s",
        route.upper(),
        elapsed,
        model_used,
        prompt[:60],
    )

    return QueryResponse(
        response=response_text,
        route=RouteType(route),
        model=model_used,
        latency_ms=round(elapsed, 2),
        confidence=confidence,
        cached=False,
        trace=QueryTrace(
            cache_check_ms=round(cache_check_ms, 2),
            routing_ms=round(routing_ms, 2),
            inference_ms=round(inference_ms, 2),
            remembering_ms=round(remembering_ms, 2),
            total_ms=round(elapsed, 2)
        )
    )


# ── Config Overrides ────────────────────────────────────────────
@app.get("/api/config", response_model=GatewayConfig)
async def get_config():
    """Retrieve current gateway configurations using safe field reflection fallbacks."""
    settings = get_settings()
    return GatewayConfig(
        similarity_threshold=getattr(settings, "similarity_threshold", 0.5),
        caching_enabled=cache.caching_enabled,  # Connects straight to live active state
        ollama_model=getattr(settings, "ollama_model", "llama3"),
        cloud_model=getattr(settings, "cloud_model", "gpt-4o"),
        cache_ttl=getattr(settings, "cache_ttl", 3600)
    )


@app.post("/api/config", response_model=GatewayConfig)
async def update_config(config: GatewayConfig):
    """Dynamically modify configuration attributes at runtime safely."""
    settings = get_settings()
    
    # Apply input fields directly to attributes if they match the model layout structure
    for key, val in config.model_dump().items():
        if hasattr(settings, key):
            setattr(settings, key, val)
    
    # CRITICAL SYNC: Keep active caching middleware toggle state synced up
    cache.caching_enabled = config.caching_enabled
    
    logger.info("⚙️ Dynamic Gateway Config updated: Cache=%s", cache.caching_enabled)
    return config


# ── Cache Inspector ─────────────────────────────────────────────
@app.get("/api/cache/keys")
async def get_cache_keys():
    """Fetch active keys in Redis with previews and sizes."""
    return await cache.get_all_cached_keys()


@app.delete("/api/cache/keys")
async def delete_cache_key(key: str = Query(...)):
    """Delete a single cached key from Redis via targeted URL query parameters matching UI grid clicks."""
    success = await cache.delete_key(key)
    if not success:
        raise HTTPException(status_code=404, detail="Key not found or could not be deleted")
    return {"status": "success", "key": key}


@app.post("/api/cache/flush")
async def flush_cache():
    """Wipe out all cached records from Redis."""
    success = await cache.flush_all()
    if not success:
        raise HTTPException(status_code=500, detail="Failed to flush cache")
    return {"status": "success", "message": "All keys purged"}


# ── Health Endpoint ─────────────────────────────────────────────
@app.get("/api/health", response_model=HealthStatus)
async def health():
    """System health check — Redis, Ollama, OpenAI status."""
    redis_ok = await cache.health_check()
    ollama_ok = await local_lane.health_check()

    all_ok = redis_ok and ollama_ok

    return HealthStatus(
        status="healthy" if all_ok else "degraded",
        redis=redis_ok,
        ollama=ollama_ok,
        openai_configured=cloud_lane.is_configured(),
        version=getattr(get_settings(), "app_version", "1.0.0"),
    )


# ── Stats Endpoint ──────────────────────────────────────────────
@app.get("/api/stats", response_model=CacheStats)
async def stats():
    """Cache and routing statistics."""
    data = await cache.get_stats()
    return CacheStats(**data)


import os

# ── Serve Dashboard UI ─────────────────────────────────────────
# Use dynamic absolute paths so it works both locally and inside Docker
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(BASE_DIR, "static")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
async def serve_dashboard():
    """Serve the main dashboard HTML layout file node."""
    return FileResponse(f"{STATIC_DIR}/index.html")