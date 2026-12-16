import asyncio
import torch
import pytest
from llm.custom_model import MiniTransformer
from llm.serving.dynamic_batching import DynamicBatcher, custom_model_executor


def test_real_model_batch_order_and_padding():
    async def run():
        model = MiniTransformer().eval()
        executor = custom_model_executor(model)
        rows = [[1, 5, 6, 7], [1, 8], [1, 9, 10]]
        expected = [await executor([row]) for row in rows]
        batcher = DynamicBatcher(executor, max_batch_tokens=12, max_wait_ms=20)
        try:
            actual = await asyncio.gather(*(batcher.submit(row) for row in rows))
            for a, e in zip(actual, expected):
                torch.testing.assert_close(torch.tensor(a), torch.tensor(e[0]), atol=1e-6, rtol=1e-5)
            assert batcher.metrics[0]["batch_size"] == 3
            assert batcher.metrics[0]["padded_tokens"] <= 12
        finally:
            await batcher.close()

    asyncio.run(run())


def test_backpressure_timeout_cancel_and_exception():
    async def run():
        async def slow(rows):
            await asyncio.sleep(0.05)
            return rows

        batcher = DynamicBatcher(slow, max_queue=1, max_wait_ms=0)
        first = asyncio.create_task(batcher.submit([1], timeout=0.01))
        await asyncio.sleep(0)
        with pytest.raises(asyncio.QueueFull):
            await batcher.submit([2])
        with pytest.raises(TimeoutError):
            await first
        await batcher.close()
        with pytest.raises(RuntimeError):
            await batcher.submit([1])

    asyncio.run(run())
