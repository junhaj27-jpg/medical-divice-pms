from collections import Counter, OrderedDict
from dataclasses import asdict, dataclass
import hashlib
import json
import math
import re
import threading
import time
import unicodedata
from backend.app.services.data import PII


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def normalized(query):
    return " ".join(unicodedata.normalize("NFC", query).split())


@dataclass(frozen=True)
class CacheContext:
    tenant_id: str
    user_id: str
    permission_scope: tuple[str, ...]
    model_version: str
    adapter_version: str
    prompt_version: str
    document_version: str
    generation_config: dict

    def namespace(self):
        data = asdict(self)
        data["permission_scope"] = sorted(self.permission_scope)
        if not self.tenant_id or not self.user_id or not self.model_version:
            raise ValueError("Explicit tenant/user/model version required")
        return hashlib.sha256(canonical(data).encode()).hexdigest()

    def key(self, query):
        return self.namespace() + ":" + hashlib.sha256(normalized(query).encode()).hexdigest()


@dataclass(frozen=True)
class CachePolicy:
    high_risk: bool = True
    state_changing_tools: bool = False
    semantic_enabled: bool = False

    def allowed(self, query, answer=None):
        return not (
            self.high_risk
            or self.state_changing_tools
            or PII.search(query)
            or re.search(
                r"\b(?:diagnos\w*|prescri\w*|treatment|dosage|approve|approval|patient)\b|진단|처방|복용|환자|치료|승인|적합.?판정",
                query,
                re.I,
            )
            or (answer is not None and PII.search(answer))
        )


class MemoryExactCache:
    def __init__(self, max_entries=256, clock=time.monotonic):
        if not 1 <= max_entries <= 10000:
            raise ValueError("Bounded cache capacity required")
        self.values = OrderedDict()
        self.clock, self.max_entries = clock, max_entries
        self.lock = threading.RLock()
        self.stats = OrderedDict()

    def _stats(self, context):
        return self._namespace_stats(context.namespace())

    def _namespace_stats(self, namespace):
        result = self.stats.setdefault(namespace, Counter())
        self.stats.move_to_end(namespace)
        while len(self.stats) > 1024:
            self.stats.popitem(last=False)
        return result

    def record_external_hit(self, context, output_tokens, latency_s):
        with self.lock:
            stats = self._stats(context)
            stats["hit"] += 1
            stats["saved_output_tokens"] += output_tokens
            stats["baseline_latency_us"] += round(latency_s * 1e6)

    def get(self, context, query, policy):
        with self.lock:
            stats = self._stats(context)
            if not policy.allowed(query):
                stats["bypass"] += 1
                return None
            key = context.key(query)
            row = self.values.get(key)
            if row and row["expires"] <= self.clock():
                self.values.pop(key)
                stats["expired"] += 1
                row = None
            if not row:
                stats["miss"] += 1
                return None
            self.values.move_to_end(key)
            stats["hit"] += 1
            stats["saved_output_tokens"] += row["output_tokens"]
            stats["baseline_latency_us"] += round(row["latency_s"] * 1e6)
            return {key: value for key, value in row.items() if key != "expires"}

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
            raise ValueError("Invalid cache TTL/value/accounting")
        with self.lock:
            key = context.key(query)
            self.values[key] = {
                "answer": answer,
                "output_tokens": output_tokens,
                "latency_s": latency_s,
                "expires": self.clock() + ttl,
            }
            self.values.move_to_end(key)
            while len(self.values) > self.max_entries:
                removed, _ = self.values.popitem(last=False)
                namespace = removed.split(":", 1)[0]
                self._namespace_stats(namespace)["eviction"] += 1
        return True

    def invalidate(self, context):
        namespace = context.namespace() + ":"
        with self.lock:
            keys = [key for key in self.values if key.startswith(namespace)]
            for key in keys:
                self.values.pop(key)
            self._stats(context)["invalidated"] += len(keys)
            return len(keys)

    def statistics(self, context):
        with self.lock:
            result = dict(self._stats(context))
            hits, misses = result.get("hit", 0), result.get("miss", 0)
            result["hit_rate"] = hits / (hits + misses) if hits + misses else None
            result["scope"] = "current-process, exact permission and model/prompt/document versions"
            result["saved_latency"] = "baseline latency sum is an estimate, not measured net speedup"
            return result


def critical_signature(query):
    tokens = re.findall(r"[\w./-]+", normalized(query), flags=re.UNICODE)
    identifiers = [
        token for token in tokens if any(char.isdigit() for char in token) or re.search(r"[A-Z]{2,}", token)
    ]
    negations = re.findall(
        r"\b(?:no|not|never|without|exclude|except|cannot)\b|\b\w+n['’]t\b|\b[가-힣]*(?:없|않|금지|제외|불가|미승인|미포함|아니)[가-힣]*|\b미[가-힣]+",
        normalized(query).casefold(),
    )
    return tuple(sorted(identifiers)), tuple(sorted(negations))


class SemanticCache:
    def __init__(self, encoder=None, threshold=0.98, max_entries=128, clock=time.monotonic):
        if not 0.9 <= threshold <= 1 or not 1 <= max_entries <= 10000:
            raise ValueError("Conservative similarity threshold and bounded entries required")
        self.encoder, self.threshold, self.max_entries, self.clock = encoder, threshold, max_entries, clock
        self.rows = OrderedDict()
        self.lock = threading.RLock()

    def _vector(self, text):
        import numpy as np

        vector = np.asarray(self.encoder(text), dtype=float)
        if (
            vector.ndim != 1
            or not vector.size
            or not np.isfinite(vector).all()
            or np.linalg.norm(vector) == 0
        ):
            raise ValueError("Finite nonzero embedding vector required")
        return vector / np.linalg.norm(vector)

    def put(self, context, query, answer, policy, ttl=300):
        if not policy.semantic_enabled or not policy.allowed(query, answer) or self.encoder is None:
            return False
        if not 0 < ttl <= 86400 or len(answer.encode()) > 65536:
            raise ValueError("Invalid semantic cache TTL/value")
        vector = self._vector(query)
        with self.lock:
            self.rows[context.key(query)] = (
                context.namespace(),
                critical_signature(query),
                vector,
                answer,
                self.clock() + ttl,
            )
            while len(self.rows) > self.max_entries:
                self.rows.popitem(last=False)
        return True

    def get(self, context, query, policy):
        if not policy.semantic_enabled or not policy.allowed(query) or self.encoder is None:
            return None
        vector, namespace, signature = self._vector(query), context.namespace(), critical_signature(query)
        best = None
        with self.lock:
            for key, (scope, critical, embedding, answer, expires) in list(self.rows.items()):
                if expires <= self.clock():
                    self.rows.pop(key)
                    continue
                if scope != namespace or critical != signature or embedding.shape != vector.shape:
                    continue
                similarity = float(embedding @ vector)
                if similarity >= self.threshold and (best is None or similarity > best["similarity"]):
                    best = {"answer": answer, "similarity": similarity, "mode": "semantic_opt_in"}
        return best

    def invalidate(self, context):
        with self.lock:
            keys = [key for key, row in self.rows.items() if row[0] == context.namespace()]
            for key in keys:
                self.rows.pop(key)
            return len(keys)
