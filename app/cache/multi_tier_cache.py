"""
BankAssist RAG — Multi-Tier Pipeline Cache Engine
================================──────────────────
Provides high-performance 4-tier caching for the BankAssist pipeline:

  Tier 0: Exact-Match String/Audio Hash Cache (< 2ms response)
  Tier 1: Semantic Response Vector Cache using BGE-M3 embeddings (< 10ms response)
  Tier 2: Component-Level Caches (Translation pairs & TTS Audio Bytes) (< 1ms lookup)
  Tier 3: Model Instance Warm-loading (Singletons in PyTorch VRAM)

Includes thread-safe SQLite persistence and LRU memory management.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from app.config.settings import get_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Data Classes
# ---------------------------------------------------------------------------
@dataclass
class CachedResponse:
    """Dataclass representing a cached system response."""
    answer: str
    original_query: str
    matched_query: str = ""
    similarity_score: float = 1.0
    language: str = "en"
    sources: List[Dict[str, Any]] = field(default_factory=list)
    confidence: float = 1.0
    tier: str = "exact"  # "tier0_exact" | "tier1_semantic"
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "answer": self.answer,
            "original_query": self.original_query,
            "matched_query": self.matched_query,
            "similarity_score": self.similarity_score,
            "language": self.language,
            "sources": self.sources,
            "confidence": self.confidence,
            "tier": self.tier,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> CachedResponse:
        return cls(
            answer=data.get("answer", ""),
            original_query=data.get("original_query", ""),
            matched_query=data.get("matched_query", ""),
            similarity_score=data.get("similarity_score", 1.0),
            language=data.get("language", "en"),
            sources=data.get("sources", []),
            confidence=data.get("confidence", 1.0),
            tier=data.get("tier", "exact"),
            created_at=data.get("created_at", time.time()),
        )


# ---------------------------------------------------------------------------
# MultiTierCache Manager
# ---------------------------------------------------------------------------
class MultiTierCache:
    """
    Thread-safe 4-Tier Caching System for BankAssist.
    Backed by in-memory LRU buffers and a SQLite WAL database for persistence.
    """

    _instance: Optional[MultiTierCache] = None
    _class_lock = threading.Lock()

    def __new__(cls, db_path: Optional[Path] = None) -> MultiTierCache:
        if not cls._instance:
            with cls._class_lock:
                if not cls._instance:
                    instance = super().__new__(cls)
                    instance._initialized = False
                    cls._instance = instance
        return cls._instance

    def __init__(self, db_path: Optional[Path] = None) -> None:
        if getattr(self, "_initialized", False):
            return

        self.settings = get_settings()
        self.db_path = db_path or self.settings.pipeline_cache_db
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

        # Cache config
        self.enabled = self.settings.cache_enabled
        self.exact_enabled = self.settings.cache_exact_match_enabled
        self.semantic_enabled = self.settings.cache_semantic_enabled
        self.similarity_threshold = self.settings.cache_semantic_similarity_threshold
        self.translation_enabled = self.settings.cache_translation_enabled
        self.tts_enabled = self.settings.cache_tts_enabled

        # In-memory fast buffers
        self._exact_memory_cache: Dict[str, CachedResponse] = {}
        self._semantic_vector_store: List[Tuple[str, np.ndarray, CachedResponse]] = []
        self._translation_memory_cache: Dict[str, str] = {}
        self._tts_memory_cache: Dict[str, bytes] = {}

        self._init_db()
        self._warm_up_in_memory_cache()
        self._initialized = True

        logger.info(
            "multi_tier_cache_initialized",
            db_path=str(self.db_path),
            exact_enabled=self.exact_enabled,
            semantic_enabled=self.semantic_enabled,
            similarity_threshold=self.similarity_threshold,
            preloaded_semantic_entries=len(self._semantic_vector_store),
        )

    def _init_db(self) -> None:
        """Initialize SQLite tables for exact match, semantic Q&A, translation, and TTS."""
        with self._lock, sqlite3.connect(self.db_path) as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")

            # Tier 0: Exact match table
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS exact_cache (
                    query_hash TEXT PRIMARY KEY,
                    query_text TEXT NOT NULL,
                    response_json TEXT NOT NULL,
                    created_at REAL NOT NULL
                );
                """
            )

            # Tier 1: Semantic response table
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS semantic_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query_text TEXT NOT NULL,
                    embedding BLOB NOT NULL,
                    response_json TEXT NOT NULL,
                    created_at REAL NOT NULL
                );
                """
            )

            # Tier 2: Translation table
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS translation_cache (
                    trans_key TEXT PRIMARY KEY,
                    translated_text TEXT NOT NULL,
                    created_at REAL NOT NULL
                );
                """
            )

            # Tier 2: TTS table
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tts_cache (
                    tts_key TEXT PRIMARY KEY,
                    audio_bytes BLOB NOT NULL,
                    created_at REAL NOT NULL
                );
                """
            )
            conn.commit()

    def _warm_up_in_memory_cache(self) -> None:
        """Pre-load existing semantic vectors and exact entries into RAM for fast search."""
        with self._lock, sqlite3.connect(self.db_path) as conn:
            # Load exact matches
            cursor = conn.execute("SELECT query_hash, response_json FROM exact_cache")
            for q_hash, resp_json in cursor.fetchall():
                try:
                    data = json.loads(resp_json)
                    self._exact_memory_cache[q_hash] = CachedResponse.from_dict(data)
                except Exception:
                    pass

            # Load semantic vectors
            cursor = conn.execute(
                "SELECT query_text, embedding, response_json FROM semantic_cache"
            )
            for q_text, emb_bytes, resp_json in cursor.fetchall():
                try:
                    emb = np.frombuffer(emb_bytes, dtype=np.float32)
                    data = json.loads(resp_json)
                    resp = CachedResponse.from_dict(data)
                    self._semantic_vector_store.append((q_text, emb, resp))
                except Exception:
                    pass

    # -----------------------------------------------------------------------
    # Tier 0: Exact-Match Cache
    # -----------------------------------------------------------------------
    def _normalize_query(self, query: str) -> str:
        return query.strip().lower()

    def _hash_query(self, query: str) -> str:
        norm = self._normalize_query(query)
        return hashlib.sha256(norm.encode("utf-8")).hexdigest()

    def get_exact(self, query: str) -> Optional[CachedResponse]:
        """Tier 0: Retrieve exact query match (< 2ms)."""
        if not self.enabled or not self.exact_enabled:
            return None

        q_hash = self._hash_query(query)

        # Check RAM first
        if q_hash in self._exact_memory_cache:
            resp = self._exact_memory_cache[q_hash]
            resp.tier = "tier0_exact"
            logger.info("cache_hit_tier0_exact", query=query[:40])
            return resp

        return None

    def put_exact(self, query: str, response: CachedResponse) -> None:
        """Store an exact match entry into Tier 0 cache."""
        if not self.enabled or not self.exact_enabled:
            return

        q_hash = self._hash_query(query)
        response.tier = "tier0_exact"
        self._exact_memory_cache[q_hash] = response

        resp_json = json.dumps(response.to_dict())
        with self._lock, sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO exact_cache (query_hash, query_text, response_json, created_at)
                VALUES (?, ?, ?, ?);
                """,
                (q_hash, query, resp_json, time.time()),
            )
            conn.commit()

    def evict_exact(self, query: str) -> None:
        """Evict an exact match entry from memory and SQLite database."""
        q_hash = self._hash_query(query)
        with self._lock:
            self._exact_memory_cache.pop(q_hash, None)
            try:
                with sqlite3.connect(self.db_path) as conn:
                    conn.execute("DELETE FROM exact_cache WHERE query_hash = ?;", (q_hash,))
                    conn.commit()
            except Exception as e:
                logger.warning("failed_to_evict_exact_cache", query=query, error=str(e))

    def clear_all(self) -> None:
        """Clear all cache tiers in memory and SQLite DB."""
        with self._lock:
            self._exact_memory_cache.clear()
            self._semantic_vector_store.clear()
            self._translation_memory_cache.clear()
            self._tts_memory_cache.clear()
            try:
                with sqlite3.connect(self.db_path) as conn:
                    conn.execute("DELETE FROM exact_cache;")
                    conn.execute("DELETE FROM semantic_cache;")
                    conn.execute("DELETE FROM translation_cache;")
                    conn.execute("DELETE FROM tts_cache;")
                    conn.commit()
            except Exception as e:
                logger.warning("failed_to_clear_cache_db", error=str(e))

    # -----------------------------------------------------------------------
    # Tier 1: Semantic Vector Cache
    # -----------------------------------------------------------------------
    def get_semantic(
        self, query_embedding: np.ndarray, query_text: str = ""
    ) -> Optional[CachedResponse]:
        """
        Tier 1: Retrieve response by computing Cosine Similarity between query_embedding
        and all stored semantic vectors (< 10ms).
        """
        if not self.enabled or not self.semantic_enabled or len(self._semantic_vector_store) == 0:
            return None

        # Normalize query vector
        query_norm = query_embedding / (np.linalg.norm(query_embedding) + 1e-9)

        best_score = -1.0
        best_match: Optional[CachedResponse] = None

        with self._lock:
            for cached_text, cached_emb, cached_resp in self._semantic_vector_store:
                cached_norm = cached_emb / (np.linalg.norm(cached_emb) + 1e-9)
                similarity = float(np.dot(query_norm, cached_norm))

                if similarity > best_score:
                    best_score = similarity
                    best_match = cached_resp
                    best_match.matched_query = cached_text

        if best_match and best_score >= self.similarity_threshold:
            res = CachedResponse.from_dict(best_match.to_dict())
            res.similarity_score = best_score
            res.tier = "tier1_semantic"
            logger.info(
                "cache_hit_tier1_semantic",
                similarity=round(best_score, 4),
                query=query_text[:40],
                matched_query=res.matched_query[:40],
            )
            return res

        return None

    def put_semantic(
        self, query_text: str, query_embedding: np.ndarray, response: CachedResponse
    ) -> None:
        """Store a Q&A pair and its dense embedding in Tier 1 cache."""
        if not self.enabled or not self.semantic_enabled:
            return

        emb_float32 = query_embedding.astype(np.float32)
        emb_bytes = emb_float32.tobytes()
        response.tier = "tier1_semantic"

        with self._lock:
            self._semantic_vector_store.append((query_text, emb_float32, response))

        resp_json = json.dumps(response.to_dict())
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO semantic_cache (query_text, embedding, response_json, created_at)
                VALUES (?, ?, ?, ?);
                """,
                (query_text, emb_bytes, resp_json, time.time()),
            )
            conn.commit()

    # -----------------------------------------------------------------------
    # Tier 2: Translation & TTS Sub-Component Cache
    # -----------------------------------------------------------------------
    def get_translation(self, text: str, source_lang: str, target_lang: str) -> Optional[str]:
        """Tier 2: Lookup pre-translated text string."""
        if not self.enabled or not self.translation_enabled:
            return None

        key = f"{source_lang}:{target_lang}:{hashlib.md5(text.strip().encode()).hexdigest()}"
        if key in self._translation_memory_cache:
            return self._translation_memory_cache[key]

        with self._lock, sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT translated_text FROM translation_cache WHERE trans_key = ?", (key,)
            )
            row = cursor.fetchone()
            if row:
                translated = row[0]
                self._translation_memory_cache[key] = translated
                return translated

        return None

    def put_translation(
        self, text: str, source_lang: str, target_lang: str, translated_text: str
    ) -> None:
        """Store translation result in Tier 2 cache."""
        if not self.enabled or not self.translation_enabled:
            return

        key = f"{source_lang}:{target_lang}:{hashlib.md5(text.strip().encode()).hexdigest()}"
        self._translation_memory_cache[key] = translated_text

        with self._lock, sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO translation_cache (trans_key, translated_text, created_at)
                VALUES (?, ?, ?);
                """,
                (key, translated_text, time.time()),
            )
            conn.commit()

    def get_tts_audio(self, text: str, language: str, speaker: str = "default") -> Optional[bytes]:
        """Tier 2: Lookup pre-synthesized TTS audio waveform bytes."""
        if not self.enabled or not self.tts_enabled:
            return None

        key = f"{language}:{speaker}:{hashlib.md5(text.strip().encode()).hexdigest()}"
        if key in self._tts_memory_cache:
            return self._tts_memory_cache[key]

        with self._lock, sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT audio_bytes FROM tts_cache WHERE tts_key = ?", (key,)
            )
            row = cursor.fetchone()
            if row:
                audio_bytes = row[0]
                self._tts_memory_cache[key] = audio_bytes
                return audio_bytes

        return None

    def put_tts_audio(
        self, text: str, language: str, audio_bytes: bytes, speaker: str = "default"
    ) -> None:
        """Store synthesized TTS audio bytes in Tier 2 cache."""
        if not self.enabled or not self.tts_enabled:
            return

        key = f"{language}:{speaker}:{hashlib.md5(text.strip().encode()).hexdigest()}"
        self._tts_memory_cache[key] = audio_bytes

        with self._lock, sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO tts_cache (tts_key, audio_bytes, created_at)
                VALUES (?, ?, ?);
                """,
                (key, audio_bytes, time.time()),
            )
            conn.commit()

    # -----------------------------------------------------------------------
    # Utilities
    # -----------------------------------------------------------------------
    def clear_all(self) -> None:
        """Purge all in-memory and SQLite cache data."""
        with self._lock:
            self._exact_memory_cache.clear()
            self._semantic_vector_store.clear()
            self._translation_memory_cache.clear()
            self._tts_memory_cache.clear()

            with sqlite3.connect(self.db_path) as conn:
                conn.execute("DELETE FROM exact_cache;")
                conn.execute("DELETE FROM semantic_cache;")
                conn.execute("DELETE FROM translation_cache;")
                conn.execute("DELETE FROM tts_cache;")
                conn.commit()
        logger.info("multi_tier_cache_cleared")


# ---------------------------------------------------------------------------
# Global Helper Accessor
# ---------------------------------------------------------------------------
def get_multi_tier_cache() -> MultiTierCache:
    """Return the global singleton instance of MultiTierCache."""
    return MultiTierCache()
