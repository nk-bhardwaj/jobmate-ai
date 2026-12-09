"""Minimal Redis lock helpers for task dedup and recovery serialization.

Locks are created with ``SET key token NX EX ttl`` so they have a finite TTL
from acquisition: a crashed process cannot leave a permanent lock. The token
is released with a compare-and-delete Lua script so a lock is only removed by
its owner.
"""

from __future__ import annotations

import contextlib
import uuid

ENQUEUE_LOCK_TTL_SECONDS = 300.0
RECOVERY_LOCK_TTL_SECONDS = 90.0


def acquire_lock(redis_client, key: str, ttl: float = ENQUEUE_LOCK_TTL_SECONDS):
    """Atomically acquire a Redis lock.

    Returns ``(True, token)`` when we hold the lock,
    ``(False, None)`` when the lock is held by another owner, or
    ``(None, None)`` when Redis is unavailable (``None`` means "error").
    """
    token = str(uuid.uuid4())
    try:
        result = redis_client.set(key, token, nx=True, ex=ttl)
    except Exception:
        return None, None
    if result is not True:
        return False, None
    return True, token


_RELEASE_LUA = "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) else return 0 end"


def release_lock(redis_client, key: str, token: str) -> None:
    """Release a lock only if we still own it."""
    with contextlib.suppress(Exception):
        redis_client.eval(_RELEASE_LUA, 1, key, token)
