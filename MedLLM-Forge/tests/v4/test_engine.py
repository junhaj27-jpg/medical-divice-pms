import asyncio
import time
import pytest
import torch
from llm.inference_engine import CustomInferenceEngine, GenerationOptions
from llm.inference_engine.exceptions import QueueCapacityError, RequestNotFoundError
from llm.custom_model.generation import generate
from llm.inference_engine.streaming import visible_text


def test_real_tokens_cached_batches_match_single_model():
    async def run():
        engine = CustomInferenceEngine()
        await engine.load_model()
        try:
            prompt = "Synthetic CAPA review"
            ids = torch.tensor([engine.tokenizer.encode(prompt)])
            expected = list(generate(engine.runner.model, ids, max_new_tokens=8))
            options = GenerationOptions(max_new_tokens=8)
            left, right = await asyncio.gather(
                engine.generate("a", prompt, options), engine.generate("b", prompt, options)
            )
            for result in (left, right):
                assert [r["token_id"] for r in result["tokens"]] == expected
                assert result["state"] == "COMPLETED" and result["kv_cache_bytes"] == 0
                assert [r["state"] for r in result["transitions"]] == [
                    "QUEUED",
                    "PREFILL",
                    "DECODING",
                    "COMPLETED",
                ]
                assert all(0 <= token["probability"] <= 1 for token in result["tokens"])
            assert left["tokens"][0]["batch_size"] == 2
            assert engine.cache.bytes == 0
            assert engine.get_metrics()["output_tokens"] == 2 * len(expected)
        finally:
            await engine.unload_model()
        assert not engine.health_check()["loaded"]

    asyncio.run(run())


def test_queue_cancel_timeout_owner_isolation_and_cleanup():
    async def run():
        engine = CustomInferenceEngine(queue_limit=2, max_active=1)
        await engine.load_model()
        try:
            first = engine.submit("a", "one")
            second = engine.submit("a", "two")
            with pytest.raises(QueueCapacityError):
                engine.submit("a", "overflow")
            with pytest.raises(RequestNotFoundError):
                await engine.cancel_request(first.identifier, "b")
            await engine.cancel_request(second.identifier, "a")
            assert second.state == "CANCELLED"
            await engine.cancel_request(first.identifier, "a")
            assert first.state == "CANCELLED"
            timed = engine.submit("a", "expire", GenerationOptions(timeout_seconds=0.00001))
            await asyncio.sleep(0.005)
            final = [row async for row in engine.events(timed)][-1]
            assert final["state"] == "TIMEOUT"
            stream = engine.stream_generate("a", "stream cancel", GenerationOptions(max_new_tokens=32))
            event = await anext(stream)
            assert event["type"] == "token"
            await engine.cancel_request(event["id"], "a")
            result = [row async for row in stream][-1]
            assert result["state"] == "CANCELLED"
            assert engine.cache.bytes == 0
        finally:
            await engine.unload_model()

    asyncio.run(run())


def test_fault_cleanup_and_graceful_shutdown():
    async def run():
        engine = CustomInferenceEngine()
        await engine.load_model()
        original = engine.runner.run

        def broken(*args):
            raise RuntimeError("injected synthetic worker failure")

        engine.runner.run = broken
        failed = await engine.generate("a", "synthetic failure")
        assert failed["state"] == "FAILED" and failed["error"] == "RuntimeError"
        assert engine.cache.bytes == 0
        engine.runner.run = original
        request = engine.submit("a", "shutdown")
        await engine.unload_model()
        assert request.state == "CANCELLED" and engine.cache.bytes == 0

    asyncio.run(run())


def test_stop_prefix_hold_and_utf8_incremental():
    assert visible_text("answer ST", ("STOP",)) == ("answer ", False)
    assert visible_text("answer STOP trailing", ("STOP",)) == ("answer ", True)
    from llm.inference_engine.tokenizer_manager import TokenizerManager

    decoder = TokenizerManager.incremental_decoder()
    pieces = [decoder.decode(bytes([b]), final=False) for b in "검토".encode()]
    assert "".join(pieces) == "검토" and "�" not in "".join(pieces)


def test_timeout_after_slow_model_step_releases_cache():
    async def run():
        engine = CustomInferenceEngine()
        await engine.load_model()
        original = engine.runner.run

        def slow(*args):
            time.sleep(0.02)
            return original(*args)

        engine.runner.run = slow
        result = await engine.generate("a", "timeout", GenerationOptions(timeout_seconds=0.01))
        assert result["state"] == "TIMEOUT" and engine.cache.bytes == 0
        await engine.unload_model()

    asyncio.run(run())


def test_idle_worker_releases_actual_kv_tensor_references():
    import gc
    import weakref

    async def run():
        engine = CustomInferenceEngine()
        await engine.load_model()
        references = []
        original = engine.runner.run

        def record(*args):
            rows = original(*args)
            references.extend(
                weakref.ref(tensor) for _, cache in rows for pair in cache.layers for tensor in pair
            )
            return rows

        engine.runner.run = record
        await engine.generate("a", "Synthetic tensor cleanup", GenerationOptions(max_new_tokens=4))
        await asyncio.sleep(0)
        gc.collect()
        assert references and all(reference() is None for reference in references)
        assert engine.cache.bytes == 0
        await engine.unload_model()

    asyncio.run(run())
