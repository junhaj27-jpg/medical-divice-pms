from dataclasses import replace
from llm.caching import CacheContext, CachePolicy, MemoryExactCache, SemanticCache


def context():
    return CacheContext(
        "tenant-a", "user-a", ("read:doc-1",), "model:1", "adapter:1", "prompt:1", "doc:1", {"temperature": 0}
    )


def test_exact_cache_acl_versions_ttl_eviction_and_invalidation():
    clock = [0.0]
    cache = MemoryExactCache(max_entries=2, clock=lambda: clock[0])
    scope, policy = context(), CachePolicy(high_risk=False)
    assert cache.put(scope, "Synthetic review", "review", policy, ttl=5, output_tokens=4, latency_s=0.1)
    assert cache.get(scope, "Synthetic   review", policy)["answer"] == "review"
    for changed in (
        replace(scope, tenant_id="other"),
        replace(scope, user_id="other"),
        replace(scope, permission_scope=("read:doc-2",)),
        replace(scope, model_version="model:2"),
        replace(scope, adapter_version="adapter:2"),
        replace(scope, prompt_version="prompt:2"),
        replace(scope, document_version="doc:2"),
        replace(scope, generation_config={"temperature": 0.7}),
    ):
        assert cache.get(changed, "Synthetic review", policy) is None
    assert cache.statistics(scope)["saved_output_tokens"] == 4
    clock[0] = 6
    assert cache.get(scope, "Synthetic review", policy) is None
    cache.put(scope, "a", "a", policy)
    cache.put(scope, "b", "b", policy)
    cache.put(scope, "c", "c", policy)
    assert cache.get(scope, "a", policy) is None
    assert cache.invalidate(scope) == 2


def test_risk_pii_mutation_and_semantic_false_matches_are_denied():
    scope = context()
    cache = MemoryExactCache()
    assert not cache.put(scope, "high risk", "approve", CachePolicy())
    assert not cache.put(scope, "test@example.com", "answer", CachePolicy(high_risk=False))
    assert not cache.put(
        scope, "change status", "done", CachePolicy(high_risk=False, state_changing_tools=True)
    )
    # Deliberately identical test embeddings prove lexical critical guards are effective.
    semantic = SemanticCache(encoder=lambda _: [1.0, 0.0, 0.0])
    enabled = CachePolicy(high_risk=False, semantic_enabled=True)
    query = "Review product ABC-123 version 1 on 2026-12-16"
    assert semantic.put(scope, query, "synthetic source", enabled)
    assert semantic.get(scope, query, enabled)
    for changed in (
        query.replace("123", "124"),
        query.replace("ABC", "XYZ"),
        query.replace("version 1", "version 2"),
        query.replace("12-16", "12-17"),
        "Do not " + query,
    ):
        assert semantic.get(scope, changed, enabled) is None
    assert semantic.get(replace(scope, user_id="other"), query, enabled) is None
    assert semantic.get(scope, query, CachePolicy(high_risk=False)) is None
