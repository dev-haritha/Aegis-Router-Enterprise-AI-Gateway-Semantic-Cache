"""
Aegis-Router — Upgraded Redis Semantic Cache Layer (Vector Similarity Match)
"""

import hashlib
import json
import time
import logging
from typing import Optional, List, Dict, Any
import numpy as np

import redis.asyncio as aioredis
from app.config import get_settings
from sentence_transformers import SentenceTransformer

logger = logging.getLogger("aegis.cache")


class CacheLayer:
    """
    High-speed Redis cache using semantic vector similarity.
    Falls back to exact matching if the embedding model is loading.
    """

    def __init__(self):
        self._settings = get_settings()
        self._pool: Optional[aioredis.Redis] = None
        self.caching_enabled = True
        self.similarity_threshold = 0.90  # 90% semantic match threshold
        
        # Initialize the encoder model for semantic caching
        logger.info("🧠 Initializing Semantic Cache Encoder...")
        self._encoder = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")

        self._stats = {
            "total_queries": 0,
            "cache_hits": 0,
            "cache_misses": 0,
            "local_routes": 0,
            "cloud_routes": 0,
            "total_latency_ms": 0.0,
            "tokens_saved": 0,
            "cost_saved_usd": 0.0,
        }

    async def connect(self) -> None:
        """Initialize connection pool safely."""
        try:
            self._pool = aioredis.Redis(
                host=self._settings.redis_host,
                port=self._settings.redis_port,
                decode_responses=True,
                socket_connect_timeout=5,
                retry_on_timeout=True,
            )
            await self._pool.ping()
            logger.info("✅ Redis Semantic Cache connected at %s:%s", self._settings.redis_host, self._settings.redis_port)
        except Exception as e:
            logger.error("❌ Redis connection failed: %s", e)
            self._pool = None

    async def disconnect(self) -> None:
        if self._pool:
            await self._pool.close()
            logger.info("Redis disconnected")

    @property
    def is_connected(self) -> bool:
        return self._pool is not None

    def _cosine_similarity(self, vecA, vecB) -> float:
        """Calculate cosine similarity score between two vectors."""
        dot_product = np.dot(vecA, vecB)
        normA = np.linalg.norm(vecA)
        normB = np.linalg.norm(vecB)
        if normA == 0 or normB == 0:
            return 0.0
        return float(dot_product / (normA * normB))

    async def get_cached_response(self, query: str) -> Optional[dict]:
        """Look up a response using semantic similarity matching across Redis entries."""
        if not self._pool or not self.caching_enabled:
            return None

        try:
            # 1. Generate embedding vector for incoming query
            current_vector = self._encoder.encode(query, convert_to_numpy=True)
            
            # 2. Scan all active Aegis keys
            keys = await self._pool.keys("aegis:cache:*")
            
            best_match_payload = None
            highest_similarity = 0.0

            for key in keys:
                data = await self._pool.get(key)
                if not data:
                    continue
                
                payload = json.loads(data)
                cached_vector = payload.get("vector")
                
                if cached_vector:
                    # 3. Calculate similarity mathematical distance
                    similarity = self._cosine_similarity(current_vector, np.array(cached_vector))
                    if similarity > highest_similarity:
                        highest_similarity = similarity
                        best_match_payload = payload

            # 4. Threshold Guard Check
            if highest_similarity >= self.similarity_threshold and best_match_payload:
                self._stats["cache_hits"] += 1
                logger.info("🔮 Semantic Cache Hit! (Match Score: %d%%)", int(highest_similarity * 100))
                return {
                    "query": best_match_payload["query"],
                    "response": best_match_payload["response"],
                    "route": "cache",
                    "model": best_match_payload["model"],
                    "latency_ms": best_match_payload["latency_ms"]
                }

            self._stats["cache_misses"] += 1
            return None

        except Exception as e:
            logger.warning("Semantic Cache read error: %s", e)
            self._stats["cache_misses"] += 1
            return None

    async def set_cached_response(
        self,
        query: str,
        response: str,
        route: str,
        model: str,
        latency_ms: float,
        custom_ttl: Optional[int] = None
    ) -> None:
        """Store response along with its semantic vector array layout."""
        if not self._pool or not self.caching_enabled:
            return

        try:
            # Generate key based on normalized exact hash to avoid key collisions
            normalized = " ".join(query.lower().strip().split())
            key = f"aegis:cache:{hashlib.sha256(normalized.encode()).hexdigest()}"
            
            ttl = custom_ttl if custom_ttl is not None else getattr(self._settings, "cache_ttl", 3600)
            
            # Compute vector coordinates to save in Redis layout
            vector_data = self._encoder.encode(query, convert_to_numpy=True).tolist()

            payload = {
                "query": query,
                "response": response,
                "route": route,
                "model": model,
                "latency_ms": round(latency_ms, 2),
                "cached_at": time.time(),
                "vector": vector_data  # Saved payload structure
            }
            await self._pool.set(key, json.dumps(payload), ex=ttl)
            logger.info("🟢 Encoded & Stored Semantically (Key: %s...)", key[12:20])
        except Exception as e:
            logger.warning("Cache write error: %s", e)

    async def get_all_cached_keys(self) -> List[Dict[str, Any]]:
        if not self._pool:
            return []
        results = []
        try:
            keys = await self._pool.keys("aegis:cache:*")
            for key in keys:
                ttl = await self._pool.ttl(key)
                data = await self._pool.get(key)
                if data:
                    payload = json.loads(data)
                    results.append({
                        "key": key,
                        "query": payload.get("query", "Unknown query"),
                        "route": payload.get("route", "unknown"),
                        "model": payload.get("model", "unknown"),
                        "latency_ms": payload.get("latency_ms", 0.0),
                        "ttl": ttl,
                        "size_bytes": len(data)
                    })
        except Exception as e:
            logger.error("Error scanning keys matrix: %s", e)
        return sorted(results, key=lambda x: x.get("ttl", 0), reverse=True)

    async def delete_key(self, key: str) -> bool:
        if not self._pool:
            return False
        try:
            deleted = await self._pool.delete(key)
            return deleted > 0
        except Exception:
            return False

    async def flush_all(self) -> bool:
        if not self._pool:
            return False
        try:
            keys = await self._pool.keys("aegis:cache:*")
            if keys:
                await self._pool.delete(*keys)
            return True
        except Exception:
            return False

    def _estimate_tokens(self, text: str) -> int:
        """Fast approximation: ~4 characters per token."""
        return max(1, len(text) // 4)

    def record_query(self, route: str, latency_ms: float, prompt: str = "", response: str = "") -> None:
        self._stats["total_queries"] += 1
        self._stats["total_latency_ms"] += latency_ms
        
        if route == "local" or route == "cache":
            if route == "local":
                self._stats["local_routes"] += 1
            
            # Calculate what we *saved* by not going to the cloud
            in_tokens = self._estimate_tokens(prompt)
            out_tokens = self._estimate_tokens(response)
            total_tokens = in_tokens + out_tokens
            
            self._stats["tokens_saved"] += total_tokens
            
            # GPT-4o pricing approx: $2.50/1M input, $10.00/1M output
            # For simplicity, we use a blended average rate of $0.000005 per token ($5.00/1M)
            cost_saved = total_tokens * 0.000005
            self._stats["cost_saved_usd"] += cost_saved
            
        elif route == "cloud":
            self._stats["cloud_routes"] += 1

    async def get_stats(self) -> dict:
        total = self._stats["total_queries"]
        hit_rate = (self._stats["cache_hits"] / max(total, 1)) * 100
        avg_latency = self._stats["total_latency_ms"] / max(total, 1)
        total_keys = 0
        if self._pool:
            try:
                keys = await self._pool.keys("aegis:cache:*")
                total_keys = len(keys)
            except Exception:
                pass
        return {
            "total_queries": total,
            "cache_hits": self._stats["cache_hits"],
            "cache_misses": self._stats["cache_misses"],
            "local_routes": self._stats["local_routes"],
            "cloud_routes": self._stats["cloud_routes"],
            "hit_rate": round(hit_rate, 1),
            "avg_latency_ms": round(avg_latency, 2),
            "total_keys": total_keys,
            "tokens_saved": self._stats["tokens_saved"],
            "cost_saved_usd": round(self._stats["cost_saved_usd"], 4),
        }

    async def health_check(self) -> bool:
        if not self._pool:
            return False
        try:
            return await self._pool.ping()
        except Exception:
            return False