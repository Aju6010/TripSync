"""Cache-aside layer supporting Redis with an automatic in-process TTL fallback."""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from collections import OrderedDict
from typing import Any, Callable

from redis import Redis, RedisError


class MemoryTTLCache:
    """Thread-safe bounded LRU cache with per-entry TTL."""

    def __init__(self, max_entries: int = 512) -> None:
        self._max_entries = max_entries
        self._lock = threading.RLock()
        self._store: OrderedDict[str, tuple[float, str]] = OrderedDict()
        self.evictions = 0

    def get(self, key: str) -> str | None:
        now = time.monotonic()
        with self._lock:
            item = self._store.get(key)
            if item is None:
                return None
            expires_at, raw = item
            if expires_at <= now:
                self._store.pop(key, None)
                self.evictions += 1
                return None
            self._store.move_to_end(key)
            return raw

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        expires_at = time.monotonic() + max(1, ttl_seconds)
        with self._lock:
            self._store[key] = (expires_at, value)
            self._store.move_to_end(key)
            while len(self._store) > self._max_entries:
                self._store.popitem(last=False)
                self.evictions += 1

    def delete_prefix(self, prefix: str) -> int:
        with self._lock:
            keys = [k for k in self._store if k.startswith(prefix)]
            for k in keys:
                self._store.pop(k, None)
            return len(keys)

    def clear(self) -> int:
        with self._lock:
            count = len(self._store)
            self._store.clear()
            return count

    def size(self) -> int:
        now = time.monotonic()
        with self._lock:
            expired = [k for k, (exp, _) in self._store.items() if exp <= now]
            for k in expired:
                self._store.pop(k, None)
                self.evictions += 1
            return len(self._store)


class CacheManager:
    """Unified cache-aside manager with Redis support and local TTL fallback."""

    def __init__(self, redis_url: str | None = None) -> None:
        self._redis_url = (redis_url if redis_url is not None else os.getenv("REDIS_URL", "")).strip()
        self._redis_client = None
        self._redis_retry_at = 0.0
        self._memory = MemoryTTLCache()
        self._lock = threading.RLock()
        self._namespace_versions: dict[str, int] = {}
        self.hits = 0
        self.misses = 0
        self.invalidations = 0
        self._hit_ms_total = 0.0
        self._miss_ms_total = 0.0

    def _get_redis(self):
        with self._lock:
            if self._redis_client is not None or not self._redis_url or time.monotonic() < self._redis_retry_at:
                return self._redis_client
            try:
                client = Redis.from_url(self._redis_url, socket_connect_timeout=0.4, socket_timeout=0.4,
                                        decode_responses=True, max_connections=32)
                client.ping()
                self._redis_client = client
            except (OSError, ValueError, RedisError):
                self._redis_retry_at = time.monotonic() + 3
            return self._redis_client

    def _redis_failed(self, client) -> None:
        with self._lock:
            if self._redis_client is client:
                self._redis_client = None
                self._redis_retry_at = time.monotonic() + 3

    @property
    def backend_name(self) -> str:
        return "redis" if self._get_redis() is not None else "memory-ttl"

    @staticmethod
    def _generation_key(namespace: str) -> str:
        return f"tripsync:cache-generation:{namespace}"

    def _cache_address(self, namespace: str, key: str):
        client = self._get_redis()
        if client is not None:
            try:
                generation_key = self._generation_key(namespace)
                generation = client.get(generation_key)
                if generation is None:
                    candidate = uuid.uuid4().hex
                    generation = candidate if client.set(generation_key, candidate, nx=True) else client.get(generation_key)
                if generation is not None:
                    return client, f"tripsync:{namespace}:v{generation}:{key}"
            except (OSError, RedisError):
                self._redis_failed(client)
        with self._lock:
            version = self._namespace_versions.get(namespace, 1)
        return None, f"tripsync:{namespace}:v{version}:{key}"

    def _read(self, client, full_key: str) -> Any | None:
        if client is not None:
            try:
                raw = client.get(full_key)
                return json.loads(raw) if raw is not None else None
            except (OSError, ValueError, RedisError):
                self._redis_failed(client)
                return None
        raw = self._memory.get(full_key)
        return json.loads(raw) if raw is not None else None

    def get(self, namespace: str, key: str) -> Any | None:
        return self._read(*self._cache_address(namespace, key))

    def set(self, namespace: str, key: str, value: Any, ttl_seconds: int = 120) -> None:
        self._write(*self._cache_address(namespace, key), value, ttl_seconds)

    def _write(self, client, full_key: str, value: Any, ttl_seconds: int) -> None:
        encoded = json.dumps(value, default=str)
        if client is not None:
            try:
                client.setex(full_key, max(1, ttl_seconds), encoded)
            except (OSError, RedisError):
                self._redis_failed(client)
        else:
            self._memory.set(full_key, encoded, ttl_seconds)

    def get_or_set(
        self,
        namespace: str,
        key: str,
        ttl_seconds: int,
        loader: Callable[[], Any],
    ) -> tuple[Any, dict[str, Any]]:
        started = time.perf_counter()
        address = self._cache_address(namespace, key)
        cached = self._read(*address)
        if cached is not None:
            elapsed_ms = (time.perf_counter() - started) * 1000
            with self._lock:
                self.hits += 1
                self._hit_ms_total += elapsed_ms
            return cached, {"hit": True, "backend": self.backend_name, "latency_ms": round(elapsed_ms, 3)}

        value = loader()
        # An invalidation during the loader leaves this fill in the old generation.
        self._write(*address, value, ttl_seconds)
        elapsed_ms = (time.perf_counter() - started) * 1000
        with self._lock:
            self.misses += 1
            self._miss_ms_total += elapsed_ms
        return value, {"hit": False, "backend": self.backend_name, "latency_ms": round(elapsed_ms, 3)}

    def invalidate_namespace(self, namespace: str) -> None:
        with self._lock:
            self._namespace_versions[namespace] = self._namespace_versions.get(namespace, 1) + 1
            self.invalidations += 1
        self._memory.delete_prefix(f"tripsync:{namespace}:")
        client = self._get_redis()
        if client is not None:
            try:
                client.set(self._generation_key(namespace), uuid.uuid4().hex)
            except (OSError, RedisError):
                self._redis_failed(client)

    def reset(self) -> None:
        with self._lock:
            self._namespace_versions.clear()
            self.hits = 0
            self.misses = 0
            self.invalidations = 0
            self._hit_ms_total = 0.0
            self._miss_ms_total = 0.0
        self._memory.clear()

    def stats(self) -> dict[str, Any]:
        with self._lock:
            total = self.hits + self.misses
            hit_rate = round((self.hits / total) * 100, 1) if total else 0.0
            avg_hit = round(self._hit_ms_total / self.hits, 3) if self.hits else 0.0
            avg_miss = round(self._miss_ms_total / self.misses, 3) if self.misses else 0.0
            return {
                "backend": self.backend_name,
                "redis_configured": bool(self._redis_url),
                "hits": self.hits,
                "misses": self.misses,
                "hit_rate_pct": hit_rate,
                "invalidations": self.invalidations,
                "evictions": self._memory.evictions,
                "entries": self._memory.size(),
                "avg_hit_ms": avg_hit,
                "avg_miss_ms": avg_miss,
            }


cache = CacheManager()
