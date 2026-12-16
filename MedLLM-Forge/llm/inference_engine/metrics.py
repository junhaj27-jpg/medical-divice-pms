from collections import Counter


def aggregate(requests, cache_bytes, queue_depth, active):
    return {
        "request_states": dict(Counter(r.state for r in requests)),
        "kv_cache_bytes": cache_bytes,
        "queue_depth": queue_depth,
        "active_requests": active,
        "output_tokens": sum(r.output_count for r in requests),
        "scope": "bounded current-process request history; not durable lifetime counters",
    }
