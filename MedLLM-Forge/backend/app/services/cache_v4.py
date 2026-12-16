from collections import OrderedDict
import os
import threading
from llm.caching import CacheContext, CachePolicy, MemoryExactCache

memory = MemoryExactCache()
contexts = OrderedDict()
lock = threading.RLock()
redis_backend = None
redis_status = "NOT_CONFIGURED"


def context_for(user, revision, config):
    context = CacheContext(
        "local:" + user["sub"], user["sub"], (user["role"],), revision, "base", "none", "none", config
    )
    with lock:
        owned = contexts.setdefault(user["sub"], OrderedDict())
        owned[context.namespace()] = context
        while len(owned) > 32:
            owned.popitem(last=False)
        contexts.move_to_end(user["sub"])
        while len(contexts) > 256:
            contexts.popitem(last=False)
    return context


def owned_contexts(user):
    with lock:
        return dict(contexts.get(user["sub"], {}))


def redis_cache():
    global redis_backend
    if redis_backend is None:
        import redis
        from llm.caching.redis_exact import RedisExactCache
        from backend.app.core.config import settings

        redis_backend = RedisExactCache(
            redis.Redis.from_url(settings.redis_url, socket_timeout=0.2, socket_connect_timeout=0.2)
        )
    return redis_backend


def get(context, query):
    global redis_status
    policy = CachePolicy(high_risk=False)
    if os.getenv("FORGE_EXACT_CACHE_BACKEND", "memory") == "redis":
        try:
            value = redis_cache().get(context, query, policy)
            redis_status = "VERIFIED"
            if value:
                memory.record_external_hit(context, value["output_tokens"], value["latency_s"])
                return value
        except Exception:
            redis_status = "BLOCKED"
    return memory.get(context, query, policy)


def put(context, query, text, tokens, latency):
    global redis_status
    policy = CachePolicy(high_risk=False)
    result = memory.put(context, query, text, policy, output_tokens=tokens, latency_s=latency)
    if os.getenv("FORGE_EXACT_CACHE_BACKEND", "memory") == "redis":
        try:
            redis_cache().put(context, query, text, policy, output_tokens=tokens, latency_s=latency)
            redis_status = "VERIFIED"
        except Exception:
            redis_status = "BLOCKED"
    return result


def invalidate(context):
    global redis_status
    removed = memory.invalidate(context)
    if os.getenv("FORGE_EXACT_CACHE_BACKEND", "memory") == "redis":
        try:
            removed += redis_cache().invalidate(context)
        except Exception:
            redis_status = "BLOCKED"
    return removed
