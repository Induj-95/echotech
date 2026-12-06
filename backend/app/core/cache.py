from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import OrderedDict
from typing import Any, Optional

from app.core.config import get_settings


class HybridCache:
    """Thread-safe cache backed by Redis when available, with an in-memory LRU fallback."""

    def __init__(self, max_local_items: int = 2048) -> None:
        self._lock = threading.RLock()
        self._local: OrderedDict[str, tuple[float, str]] = OrderedDict()
        self._max_items = max_local_items
        self._redis = None
        self._redis_checked = False
        self.hits = 0
        self.misses = 0

    def _get_redis(self):
        if self._redis_checked:
            return self._redis
        self._redis_checked = True
        settings = get_settings()
        if not settings.redis_url:
            return None
        try:
            import redis

            client = redis.from_url(settings.redis_url, decode_responses=True, socket_connect_timeout=1.0)
            client.ping()
            self._redis = client
        except Exception:
            self._redis = None
        return self._redis

    @property
    def backend_name(self) -> str:
        return "redis" if self._get_redis() is not None else "memory-lru"

    def get_json(self, key: str) -> Optional[Any]:
        r = self._get_redis()
        if r is not None:
            try:
                raw = r.get(key)
                if raw is not None:
                    self.hits += 1
                    return json.loads(raw)
                self.misses += 1
                return None
            except Exception:
                pass

        with self._lock:
            item = self._local.get(key)
            if item is None:
                self.misses += 1
                return None
            expires_at, raw = item
            if expires_at > 0 and time.time() > expires_at:
                del self._local[key]
                self.misses += 1
                return None
            self._local.move_to_end(key)
            self.hits += 1
            return json.loads(raw)

    def set_json(self, key: str, value: Any, ttl_seconds: int = 3600) -> None:
        raw = json.dumps(value)
        r = self._get_redis()
        if r is not None:
            try:
                r.setex(key, ttl_seconds, raw)
                return
            except Exception:
                pass

        with self._lock:
            expires_at = time.time() + ttl_seconds if ttl_seconds > 0 else 0
            self._local[key] = (expires_at, raw)
            self._local.move_to_end(key)
            while len(self._local) > self._max_items:
                self._local.popitem(last=False)

    def delete_prefix(self, prefix: str) -> None:
        r = self._get_redis()
        if r is not None:
            try:
                for k in r.scan_iter(f"{prefix}*"):
                    r.delete(k)
            except Exception:
                pass
        with self._lock:
            keys = [k for k in self._local.keys() if k.startswith(prefix)]
            for k in keys:
                del self._local[k]


_cache_instance = HybridCache()


def get_cache() -> HybridCache:
    return _cache_instance


def stable_cache_key(namespace: str, *parts: Any) -> str:
    payload = json.dumps(parts, sort_keys=True, default=str)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32]
    return f"echo:{namespace}:{digest}"
