"""
Aegis-Router — Pydantic Request / Response Schemas
"""

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from enum import Enum


# ── Route Enum ──────────────────────────────────────────────────
class RouteType(str, Enum):
    CACHE = "cache"
    LOCAL = "local"
    CLOUD = "cloud"


# ── Request ─────────────────────────────────────────────────────
class QueryRequest(BaseModel):
    """Incoming user prompt."""
    prompt: str = Field(..., min_length=1, max_length=10000, description="The user query")


# ── Trace Schema ────────────────────────────────────────────────
class QueryTrace(BaseModel):
    """Microsecond pipeline timing breakdown."""
    cache_check_ms: float = 0.0
    routing_ms: float = 0.0
    inference_ms: float = 0.0
    remembering_ms: float = 0.0
    total_ms: float = 0.0


# ── Response ────────────────────────────────────────────────────
class QueryResponse(BaseModel):
    """Full gateway response with routing metadata and dynamic traces."""
    response: str
    route: RouteType
    model: str
    latency_ms: float = Field(..., description="End-to-end latency in milliseconds")
    confidence: Optional[float] = Field(None, description="Router confidence score")
    cached: bool = False
    trace: Optional[QueryTrace] = None


# ── Health ──────────────────────────────────────────────────────
class HealthStatus(BaseModel):
    """System health report."""
    status: str
    redis: bool
    ollama: bool
    openai_configured: bool
    version: str


# ── Stats ───────────────────────────────────────────────────────
class CacheStats(BaseModel):
    """Cache and routing statistics."""
    total_queries: int = 0
    cache_hits: int = 0
    cache_misses: int = 0
    local_routes: int = 0
    cloud_routes: int = 0
    hit_rate: float = 0.0
    avg_latency_ms: float = 0.0
    total_keys: int = 0
    tokens_saved: int = 0
    cost_saved_usd: float = 0.0


# ── Config Override Schema ──────────────────────────────────────
class GatewayConfig(BaseModel):
    """Dynamic gateway settings configured from the dashboard."""
    similarity_threshold: float = Field(..., ge=0.0, le=1.0)
    caching_enabled: bool
    ollama_model: str
    cloud_model: str
    cache_ttl: int = Field(..., gt=0)

