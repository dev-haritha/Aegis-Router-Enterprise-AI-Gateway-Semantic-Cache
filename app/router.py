"""
Aegis-Router — Semantic Router (The Brain)
Classifies user intent using sentence-transformer embeddings
and cosine similarity against pre-computed intent cluster centroids.
"""

import logging
import numpy as np
from typing import Tuple

from app.config import get_settings

logger = logging.getLogger("aegis.router")


# ── Intent Seed Phrases ─────────────────────────────────────────
# These define the "personality" of each routing lane.

SIMPLE_INTENTS = [
    "hello",
    "hi there",
    "hey how are you",
    "good morning",
    "what's up",
    "tell me a joke",
    "who are you",
    "what is your name",
    "thank you",
    "goodbye",
    "what time is it",
    "what is the weather like",
    "define photosynthesis",
    "what is the capital of France",
    "how tall is Mount Everest",
    "what does HTML stand for",
    "say something nice",
    "tell me a fun fact",
    "what color is the sky",
    "how do you say hello in Spanish",
]

COMPLEX_INTENTS = [
    "write a Python implementation of merge sort with detailed comments",
    "explain the mathematical proof behind Bayes theorem step by step",
    "debug this React component that has a memory leak in useEffect",
    "design a microservices architecture for an e-commerce platform",
    "write a recursive SQL query to find all descendants in a tree",
    "implement a transformer attention mechanism from scratch in PyTorch",
    "analyze the time complexity of this dynamic programming solution",
    "create a comprehensive REST API with authentication and rate limiting",
    "explain how garbage collection works in the JVM with generational heap",
    "write unit tests with edge cases for a binary search tree implementation",
    "build a neural network from scratch using only numpy",
    "compare and contrast different database indexing strategies with examples",
    "implement a distributed consensus algorithm like Raft",
    "write a compiler front-end with lexer and parser for a simple language",
    "design a real-time collaborative editing system like Google Docs",
    "explain the CAP theorem with practical distributed system examples",
    "optimize this SQL query that is doing a full table scan on a million rows",
    "write a multithreaded web crawler with proper synchronization",
    "implement OAuth 2.0 authorization code flow from scratch",
    "create a custom webpack plugin that analyzes bundle dependencies",
]


class SemanticRouter:
    """
    Classifies user queries as 'simple' (→ local Ollama) or 'complex' (→ cloud API)
    using cosine similarity against pre-computed intent cluster centroids.
    """

    def __init__(self):
        self._model = None
        self._simple_centroid: np.ndarray | None = None
        self._complex_centroid: np.ndarray | None = None
        self._settings = get_settings()
        self._ready = False

    async def initialize(self) -> None:
        """
        Load the sentence-transformer model and pre-compute
        intent cluster centroids. Called once at server startup.
        """
        try:
            logger.info("🧠 Loading embedding model: %s ...", self._settings.embedding_model)
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self._settings.embedding_model)

            # Encode seed phrases and compute centroids
            simple_embeddings = self._model.encode(SIMPLE_INTENTS, normalize_embeddings=True)
            complex_embeddings = self._model.encode(COMPLEX_INTENTS, normalize_embeddings=True)

            self._simple_centroid = np.mean(simple_embeddings, axis=0)
            self._simple_centroid /= np.linalg.norm(self._simple_centroid)

            self._complex_centroid = np.mean(complex_embeddings, axis=0)
            self._complex_centroid /= np.linalg.norm(self._complex_centroid)

            self._ready = True
            logger.info("✅ Semantic Router ready — %d simple / %d complex seed phrases",
                        len(SIMPLE_INTENTS), len(COMPLEX_INTENTS))

        except Exception as e:
            logger.error("❌ Semantic Router initialization failed: %s", e)
            self._ready = False

    def classify(self, query: str) -> Tuple[str, float]:
        """
        Classify a query as 'local' or 'cloud'.

        Returns:
            (route, confidence) — e.g. ("local", 0.87) or ("cloud", 0.92)

        Fallback: If the router isn't loaded, defaults to "cloud" for safety.
        """
        if not self._ready or self._model is None:
            logger.warning("Router not ready — defaulting to cloud")
            return ("cloud", 0.0)

        # Encode the user query
        query_embedding = self._model.encode(query, normalize_embeddings=True)

        # Cosine similarity (embeddings are already normalized)
        simple_score = float(np.dot(query_embedding, self._simple_centroid))
        complex_score = float(np.dot(query_embedding, self._complex_centroid))

        logger.debug(
            "Scores — simple: %.4f | complex: %.4f | threshold: %.2f",
            simple_score, complex_score, self._settings.similarity_threshold,
        )

        # Routing decision
        if simple_score > complex_score and simple_score > self._settings.similarity_threshold:
            return ("local", round(simple_score, 4))
        else:
            return ("cloud", round(complex_score, 4))

    @property
    def is_ready(self) -> bool:
        return self._ready
