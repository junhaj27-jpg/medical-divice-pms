import json
import math


class RedisExactCache:
    """Redis is explicit configuration. Failure degrades to a cache miss, never a fake hit."""

    def __init__(self, client):
        self.client = client

    @staticmethod
    def key(context, query):
        return "forge:cache:v4:" + context.key(query)

    def get(self, context, query, policy):
        if not policy.allowed(query):
            return None
        raw = self.client.get(self.key(context, query))
        if raw is None:
            return None
        row = json.loads(raw)
        if row.get("namespace") != context.namespace():
            return None
        return row

    def put(self, context, query, answer, policy, ttl=300, output_tokens=0, latency_s=0):
        if not policy.allowed(query, answer):
            return False
        if (
            not 0 < ttl <= 86400
            or len(answer.encode()) > 65536
            or output_tokens < 0
            or not math.isfinite(latency_s)
            or latency_s < 0
        ):
            raise ValueError("Invalid cache value/accounting")
        row = {
            "namespace": context.namespace(),
            "answer": answer,
            "output_tokens": output_tokens,
            "latency_s": latency_s,
        }
        self.client.set(self.key(context, query), json.dumps(row, ensure_ascii=False), ex=math.ceil(ttl))
        return True

    def invalidate(self, context):
        count = 0
        # Namespace is a SHA256 from authenticated scope, never a user glob.
        for key in self.client.scan_iter(match="forge:cache:v4:" + context.namespace() + ":*", count=100):
            count += self.client.delete(key)
        return count
