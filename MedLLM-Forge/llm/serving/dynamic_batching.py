"""Bounded length-aware batching for a caller-owned model (never wraps vLLM)."""

import asyncio
from dataclasses import dataclass
import time
import uuid


@dataclass
class Request:
    identifier: str
    tokens: list[int]
    deadline: float
    future: asyncio.Future


class DynamicBatcher:
    def __init__(self, executor, max_batch_size=8, max_batch_tokens=1024, max_wait_ms=10, max_queue=64):
        if min(max_batch_size, max_batch_tokens, max_queue) < 1 or not 0 <= max_wait_ms <= 1000:
            raise ValueError("Invalid batch limits")
        self.executor = executor
        self.max_batch_size = max_batch_size
        self.max_batch_tokens = max_batch_tokens
        self.max_wait = max_wait_ms / 1000
        self.queue = asyncio.Queue(maxsize=max_queue)
        self.worker = None
        self.closed = False
        self.metrics = []

    async def submit(self, tokens, timeout=30):
        if self.closed:
            raise RuntimeError("Batcher closed")
        if not tokens or len(tokens) > self.max_batch_tokens or timeout <= 0:
            raise ValueError("Invalid prompt or deadline")
        loop = asyncio.get_running_loop()
        future = loop.create_future()
        request = Request(uuid.uuid4().hex, list(tokens), time.monotonic() + timeout, future)
        # Immediate backpressure: an unbounded producer cannot wait outside the queue.
        self.queue.put_nowait(request)
        if self.worker is None:
            self.worker = asyncio.create_task(self._run())
        try:
            return await asyncio.wait_for(future, timeout)
        finally:
            if not future.done():
                future.cancel()

    async def _run(self):
        pending = []
        batch = []
        try:
            while True:
                if not pending:
                    pending.append(await self.queue.get())
                until = time.monotonic() + self.max_wait
                while len(pending) < self.queue.maxsize:
                    wait = until - time.monotonic()
                    if wait <= 0:
                        break
                    try:
                        pending.append(await asyncio.wait_for(self.queue.get(), wait))
                    except asyncio.TimeoutError:
                        break
                active = []
                for request in pending:
                    if request.future.done():
                        continue
                    if request.deadline <= time.monotonic():
                        request.future.set_exception(TimeoutError("Request expired before batch"))
                    else:
                        active.append(request)
                pending = sorted(active, key=lambda r: len(r.tokens))
                if not pending:
                    continue
                batch = [pending.pop(0)]
                while pending and len(batch) < self.max_batch_size:
                    if len(pending[0].tokens) * (len(batch) + 1) > self.max_batch_tokens:
                        break
                    batch.append(pending.pop(0))
                start = time.monotonic()
                try:
                    values = await self.executor([r.tokens for r in batch])
                    if len(values) != len(batch):
                        raise ValueError("Batch executor returned wrong result count")
                    for request, value in zip(batch, values):
                        if not request.future.done():
                            if time.monotonic() >= request.deadline:
                                request.future.set_exception(TimeoutError("Request expired during execution"))
                            else:
                                request.future.set_result(value)
                    self.metrics.append(
                        {
                            "batch_size": len(batch),
                            "tokens": sum(len(r.tokens) for r in batch),
                            "padded_tokens": max(len(r.tokens) for r in batch) * len(batch),
                            "execution_s": time.monotonic() - start,
                        }
                    )
                    self.metrics[:] = self.metrics[-1000:]
                except Exception as exc:
                    for request in batch:
                        if not request.future.done():
                            request.future.set_exception(exc)
        finally:
            for request in pending + batch:
                if not request.future.done():
                    request.future.cancel()
            while not self.queue.empty():
                request = self.queue.get_nowait()
                if not request.future.done():
                    request.future.cancel()

    async def close(self):
        self.closed = True
        if self.worker:
            self.worker.cancel()
            try:
                await self.worker
            except asyncio.CancelledError:
                pass

    async def stream_tokens(self, tokens, max_new_tokens=16, eos_id=2, timeout=30, max_context=128):
        """Greedy per-request decode through the same bounded batching queue.

        Full context is recomputed at each step. This path does not claim continuous
        paged-KV batching or vLLM equivalence.
        """
        if max_new_tokens < 0 or len(tokens) + max_new_tokens > max_context:
            raise ValueError("Decode exceeds context budget")
        deadline, sequence = time.monotonic() + timeout, list(tokens)
        for _ in range(max_new_tokens):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Streaming request expired")
            logits = await self.submit(sequence, timeout=remaining)
            token = max(range(len(logits)), key=logits.__getitem__)
            yield token
            if token == eos_id:
                return
            sequence.append(token)


def custom_model_executor(model):
    """Actual padded prefill; returns next-token logits in the caller's row order."""
    import torch

    def execute(rows):
        length = max(map(len, rows))
        ids = torch.tensor(
            [r + [0] * (length - len(r)) for r in rows], device=next(model.parameters()).device
        )
        mask = (
            torch.arange(length, device=ids.device)[None]
            < torch.tensor(list(map(len, rows)), device=ids.device)[:, None]
        )
        with torch.inference_mode():
            logits = model(ids, attention_mask=mask).logits
        return [logits[index, len(row) - 1].cpu().tolist() for index, row in enumerate(rows)]

    async def invoke(rows):
        return await asyncio.to_thread(execute, rows)

    return invoke
