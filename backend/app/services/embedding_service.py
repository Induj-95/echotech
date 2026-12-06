from __future__ import annotations

import hashlib
import math
import re
from typing import Dict, List, Sequence

import httpx
import numpy as np
from sqlalchemy.orm import Session

from app.core.cache import get_cache, stable_cache_key
from app.core.config import get_settings
from app.core.runtime_config import get_runtime_ai_config
from app.models.audit import TokenUsageLog

# Curated semantic concept clusters so local dense embeddings bridge vocabulary gaps
# across unrelated projects (e.g. "HikariCP pool exhaustion" <-> "PgBouncer connection saturation").
CONCEPT_CLUSTERS: Dict[str, List[str]] = {
    "db_connection_pool": [
        "database", "postgres", "postgresql", "mysql", "sql", "pool", "pooling", "connection",
        "pgbouncer", "hikari", "hikaricp", "exhaustion", "saturation", "max_connections",
        "timeout", "wait", "deadlock", "lock", "contention", "leak", "idle", "acquire",
    ],
    "db_query_perf": [
        "query", "latency", "slow", "index", "idx", "btree", "gin", "scan", "seq", "explain",
        "vacuum", "bloat", "n+1", "pagination", "cursor", "offset", "replica", "read",
    ],
    "caching_memory": [
        "cache", "redis", "memcached", "ttl", "eviction", "oom", "memory", "heap", "lru",
        "invalidation", "stale", "hit", "miss", "stampede",
    ],
    "resilience_retry": [
        "retry", "backoff", "exponential", "jitter", "circuit", "breaker", "fallback",
        "rate", "limit", "throttle", "429", "503", "504", "outage", "incident", "recovery",
    ],
    "auth_security": [
        "auth", "authentication", "jwt", "token", "oauth", "rbac", "permission", "role",
        "secret", "key", "encryption", "tls", "cors", "csrf", "unauthorized", "403", "401",
    ],
    "queue_async": [
        "queue", "worker", "background", "async", "kafka", "celery", "rq", "job", "batch",
        "consumer", "lag", "dlq", "idempotent", "idempotency", "webhook",
    ],
    "infra_deploy": [
        "docker", "kubernetes", "k8s", "container", "pod", "cloud", "aws", "gcp", "render",
        "deploy", "deployment", "migration", "rollback", "cpu", "autoscaling",
    ],
    "frontend_ui": [
        "nextjs", "react", "typescript", "ui", "ux", "render", "hydration", "bundle",
        "streaming", "sse", "websocket", "dashboard", "accessibility",
    ],
    "ai_search": [
        "llm", "embedding", "vector", "pgvector", "rag", "retrieval", "semantic", "hybrid",
        "chunk", "citation", "hallucination", "token", "prompt", "rerank",
    ],
}

_TOKEN_TO_CONCEPTS: Dict[str, List[str]] = {}
for _concept, _words in CONCEPT_CLUSTERS.items():
    for _w in _words:
        _TOKEN_TO_CONCEPTS.setdefault(_w, []).append(_concept)


def _normalize_token(tok: str) -> str:
    t = tok.lower()
    for suffix in ("ation", "ment", "ness", "ing", "ied", "ies", "ed", "es", "s"):
        if len(t) > len(suffix) + 3 and t.endswith(suffix):
            return t[: -len(suffix)]
    return t


def _hashed_projection(text: str, dim: int = 384) -> List[float]:
    vec = np.zeros(dim, dtype=np.float32)
    raw_tokens = re.findall(r"[a-zA-Z0-9_+#.-]{2,}", text.lower())
    if not raw_tokens:
        return vec.tolist()

    counts: Dict[str, float] = {}
    for i, tok in enumerate(raw_tokens):
        stem = _normalize_token(tok)
        counts[tok] = counts.get(tok, 0.0) + 1.0
        if stem != tok:
            counts[stem] = counts.get(stem, 0.0) + 0.7
        # Concept bridge expansion
        for concept in _TOKEN_TO_CONCEPTS.get(tok, []) + _TOKEN_TO_CONCEPTS.get(stem, []):
            key = f"__concept__{concept}"
            counts[key] = counts.get(key, 0.0) + 1.35
        # Bigrams for phrase specificity
        if i + 1 < len(raw_tokens):
            bg = f"{stem}_{_normalize_token(raw_tokens[i + 1])}"
            counts[bg] = counts.get(bg, 0.0) + 0.9
        # Character 4-grams for typo/compound tolerance
        if len(tok) >= 5:
            for k in range(len(tok) - 3):
                cg = f"c4:{tok[k:k+4]}"
                counts[cg] = counts.get(cg, 0.0) + 0.25

    for feat, tf in counts.items():
        weight = 1.0 + math.log(max(tf, 1.0))
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=16).digest()
        idx1 = int.from_bytes(digest[0:4], "little") % dim
        idx2 = int.from_bytes(digest[4:8], "little") % dim
        sign1 = 1.0 if (digest[8] & 1) == 0 else -1.0
        sign2 = 1.0 if (digest[9] & 1) == 0 else -1.0
        vec[idx1] += sign1 * weight
        vec[idx2] += sign2 * (weight * 0.5)

    norm = float(np.linalg.norm(vec))
    if norm > 1e-9:
        vec /= norm
    return [round(float(x), 6) for x in vec]


def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na < 1e-9 or nb < 1e-9:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


class EmbeddingService:
    """Configurable embedding abstraction with batching, caching, and local fallback."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.cache = get_cache()

    def active_provider_and_model(self, db: Optional[Session] = None) -> tuple[str, str]:
        provider = get_runtime_ai_config(db).embedding_provider
        if provider == "openai":
            return "openai", self.settings.openai_embedding_model
        if provider == "gemini":
            return "gemini", self.settings.gemini_embedding_model
        if provider == "ollama":
            return "ollama", self.settings.ollama_embedding_model
        return "local", f"local-semantic-proj-{self.settings.embedding_dimension}"

    def embed_texts(
        self,
        texts: List[str],
        db: Optional[Session] = None,
        document_id: Optional[str] = None,
    ) -> List[List[float]]:
        if not texts:
            return []

        rt = get_runtime_ai_config(db)
        provider, model = self.active_provider_and_model(db=db)
        results: List[Optional[List[float]]] = [None] * len(texts)
        missing_indices: List[int] = []
        missing_texts: List[str] = []

        for idx, text in enumerate(texts):
            if rt.enable_embedding_cache:
                key = stable_cache_key("emb", provider, model, self.settings.embedding_dimension, text)
                cached = self.cache.get_json(key)
                if cached is not None:
                    results[idx] = cached
                    continue
            missing_indices.append(idx)
            missing_texts.append(text)

        if missing_texts:
            computed = self._compute_batch(provider, model, missing_texts, db=db, document_id=document_id)
            for idx, vec, text in zip(missing_indices, computed, missing_texts):
                results[idx] = vec
                if rt.enable_embedding_cache:
                    key = stable_cache_key("emb", provider, model, self.settings.embedding_dimension, text)
                    self.cache.set_json(key, vec, ttl_seconds=86400 * 7)

        return [r if r is not None else [0.0] * self.settings.embedding_dimension for r in results]

    def embed_query(self, text: str, db: Optional[Session] = None) -> List[float]:
        return self.embed_texts([text], db=db)[0]

    def _compute_batch(
        self,
        provider: str,
        model: str,
        texts: List[str],
        db: Optional[Session] = None,
        document_id: Optional[str] = None,
    ) -> List[List[float]]:
        est_tokens = sum(max(1, len(t) // 4) for t in texts)
        vectors: Optional[List[List[float]]] = None

        if provider == "openai" and self.settings.openai_api_key:
            try:
                from openai import OpenAI

                client = OpenAI(api_key=self.settings.openai_api_key)
                resp = client.embeddings.create(
                    model=model,
                    input=texts,
                    dimensions=self.settings.embedding_dimension,
                )
                vectors = [item.embedding for item in resp.data]
                est_tokens = getattr(resp.usage, "total_tokens", est_tokens)
            except Exception:
                vectors = None

        elif provider == "gemini" and self.settings.gemini_api_key:
            try:
                vectors = []
                for t in texts:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:embedContent?key={self.settings.gemini_api_key}"
                    r = httpx.post(
                        url,
                        json={
                            "content": {"parts": [{"text": t}]},
                            "outputDimensionality": self.settings.embedding_dimension,
                        },
                        timeout=20.0,
                    )
                    r.raise_for_status()
                    vectors.append(r.json()["embedding"]["values"])
            except Exception:
                vectors = None

        elif provider == "ollama":
            try:
                vectors = []
                for t in texts:
                    r = httpx.post(
                        f"{self.settings.ollama_base_url}/api/embeddings",
                        json={"model": model, "prompt": t},
                        timeout=20.0,
                    )
                    r.raise_for_status()
                    raw = r.json()["embedding"]
                    # Pad/truncate to configured dim and normalize
                    arr = np.zeros(self.settings.embedding_dimension, dtype=np.float32)
                    n = min(len(raw), self.settings.embedding_dimension)
                    arr[:n] = raw[:n]
                    norm = float(np.linalg.norm(arr))
                    if norm > 1e-9:
                        arr /= norm
                    vectors.append(arr.tolist())
            except Exception:
                vectors = None

        if vectors is None:
            provider = "local"
            model = f"local-semantic-proj-{self.settings.embedding_dimension}"
            vectors = [_hashed_projection(t, self.settings.embedding_dimension) for t in texts]

        if db is not None:
            cost_per_1k = 0.00002 if provider == "openai" else 0.0
            db.add(
                TokenUsageLog(
                    operation="embedding",
                    provider=provider,
                    model=model,
                    input_tokens=est_tokens,
                    output_tokens=0,
                    estimated_cost_usd=round((est_tokens / 1000.0) * cost_per_1k, 6),
                    cache_hit=False,
                    document_id=document_id,
                )
            )
            db.commit()

        return vectors
