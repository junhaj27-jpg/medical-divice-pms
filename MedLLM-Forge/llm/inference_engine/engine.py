import asyncio
from concurrent.futures import ThreadPoolExecutor
import time
import torch
from .request import EngineRequest, GenerationOptions, TERMINAL
from .tokenizer_manager import TokenizerManager
from .model_runner import ModelRunner
from .cache_manager import CacheManager
from .batch_manager import form_batches
from .scheduler import RequestScheduler
from .sequence_manager import SequenceManager
from .token_sampler import sample_token
from .streaming import visible_text
from .metrics import aggregate
from .exceptions import ModelUnavailableError, RequestNotFoundError, QueueCapacityError


class CustomInferenceEngine:
    """One model worker, bounded token batches, per-request KV and RNG state.

    Byte-tokenized Tiny research engine. Cached batches group equal physical
    context lengths; this is not vLLM's paged attention or a production scheduler.
    """

    def __init__(
        self,
        queue_limit=32,
        max_active=4,
        max_batch_size=4,
        max_batch_tokens=512,
        cache_budget_bytes=64 * 1024 * 1024,
    ):
        if min(queue_limit, max_active, max_batch_size, max_batch_tokens, cache_budget_bytes) < 1:
            raise ValueError("Positive engine limits required")
        if queue_limit + max_active > 256:
            raise ValueError("Queue and active limits exceed bounded history")
        self.tokenizer = TokenizerManager()
        self.cache = CacheManager(cache_budget_bytes)
        self.scheduler = RequestScheduler(queue_limit, max_active)
        self.sequences = SequenceManager()
        self.max_batch_size, self.max_batch_tokens = max_batch_size, max_batch_tokens
        self.runner = None
        self.worker = None
        self.executor = None
        self.wake = asyncio.Event()
        self.closing = False
        self.model_revision = None
        self.lifecycle = asyncio.Lock()

    async def load_model(self, checkpoint=None, seed=7, runner=None):
        async with self.lifecycle:
            return await self._load_model(checkpoint, seed, runner)

    async def _load_model(self, checkpoint=None, seed=7, runner=None):
        if self.runner:
            raise ValueError("Unload current engine model before loading another")
        self.runner = runner or await asyncio.to_thread(ModelRunner.load, checkpoint, seed)
        from llm.serving.multi_lora import fingerprint

        self.model_revision = "tiny-sha256:" + fingerprint(self.runner.model)
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="forge-token-worker")
        self.closing = False
        self.wake = asyncio.Event()
        self.worker = asyncio.create_task(self._run())
        return self.health_check()

    async def unload_model(self):
        async with self.lifecycle:
            return await self._unload_model()

    async def _unload_model(self):
        if not self.runner:
            return
        self.closing = True
        for request in self.sequences.requests.values():
            if request.state not in TERMINAL:
                request.cancel_requested = True
        self.wake.set()
        if self.worker:
            await self.worker  # wait for the in-flight model pass before releasing tensors
        self.cache.clear()
        self.runner = None
        if self.executor:
            self.executor.shutdown(wait=True, cancel_futures=True)
        self.executor, self.worker = None, None

    def submit(self, owner, prompt, options=None):
        if not self.runner or self.closing:
            raise ModelUnavailableError("Load an educational model before inference")
        options = options or GenerationOptions()
        options.validate()
        tokenization_started = time.monotonic()
        ids = self.tokenizer.encode(prompt)
        tokenization_s = time.monotonic() - tokenization_started
        if len(ids) + options.max_new_tokens > self.runner.model.config.max_sequence_length:
            raise ValueError("Prompt plus generation exceeds actual model context window")
        if len(ids) > self.max_batch_tokens:
            raise ValueError("Prompt exceeds engine batch token budget")
        if len(self.scheduler.pending) >= self.scheduler.queue_limit:
            raise QueueCapacityError("Inference queue full")
        request = EngineRequest(owner, prompt, ids, options, created=tokenization_started, tokenization_s=tokenization_s)
        request.decoder = self.tokenizer.incremental_decoder()
        request.generator = torch.Generator(device=next(self.runner.model.parameters()).device).manual_seed(
            options.seed
        )
        self.sequences.add(request)
        self.scheduler.enqueue(request)
        self.wake.set()
        return request

    def owned_request(self, identifier, owner):
        request = self.sequences.requests.get(identifier)
        if not request or request.owner != owner:
            raise RequestNotFoundError("Request not found")
        return request

    async def cancel_request(self, identifier, owner):
        request = self.owned_request(identifier, owner)
        if request.state not in TERMINAL:
            request.cancel_requested = True
            if request.identifier not in self.scheduler.active:
                self.scheduler.pending.remove(request)
                self._finish(request, "CANCELLED", "cancelled")
            self.wake.set()
        return request.summary()

    async def events(self, request):
        try:
            while True:
                event = await request.events.get()
                yield event
                if event["type"] == "done":
                    return
        finally:
            if request.state not in TERMINAL:
                await self.cancel_request(request.identifier, request.owner)

    async def stream_generate(self, owner, prompt, options=None):
        request = self.submit(owner, prompt, options)
        async for event in self.events(request):
            yield event

    async def generate(self, owner, prompt, options=None):
        events = [event async for event in self.stream_generate(owner, prompt, options)]
        return {**events[-1], "tokens": [event for event in events if event["type"] == "token"]}

    def _finish(self, request, state, reason, error=None):
        if request.state in TERMINAL:
            return
        request.stream_text += request.decoder.decode(b"", final=True)
        text, _ = visible_text(request.stream_text, request.options.stop, final=True)
        request.transition(state)
        request.finish_reason, request.error = reason, error
        self.cache.release(request.identifier)
        self.scheduler.remove(request.identifier)
        request.events.put_nowait(
            {
                "type": "done",
                **request.summary(),
                "text": text,
                "model_revision": self.model_revision,
                "pretrained": False,
                "training_steps": self.runner.model.training_steps,
                "kv_cache_bytes": 0,
            }
        )
        # The completion event owns the returned text; historical records retain
        # only token counts/transitions to avoid storing raw sensitive prompts.
        request.prompt = ""
        request.input_ids.clear()
        request.output_ids.clear()
        request.stream_text = request.emitted_text = ""
        request.generator = request.decoder = None

    def _expired_or_cancelled(self, request):
        if request.cancel_requested:
            self._finish(request, "CANCELLED", "cancelled")
            return True
        if time.monotonic() >= request.deadline:
            self._finish(request, "TIMEOUT", "deadline")
            return True
        return request.state in TERMINAL

    async def _run(self):
        while True:
            self.scheduler.admit()
            for request in list(self.scheduler.active.values()):
                if not self._expired_or_cancelled(request) and request.state == "QUEUED":
                    request.transition("PREFILL")
            active = list(self.scheduler.active.values())
            if not active:
                if self.closing:
                    return
                self.wake.clear()
                if self.scheduler.pending:
                    continue
                await self.wake.wait()
                continue
            batches = form_batches(active, self.cache, self.max_batch_size, self.max_batch_tokens)
            for batch in batches:
                batch = [request for request in batch if not self._expired_or_cancelled(request)]
                if not batch:
                    continue
                started = time.monotonic()
                output = logits = cache = previous = None
                try:
                    output = await asyncio.get_running_loop().run_in_executor(
                        self.executor, self.runner.run, batch, self.cache.items
                    )
                    elapsed = time.monotonic() - started
                    for request, (logits, cache) in zip(batch, output):
                        if self._expired_or_cancelled(request):
                            continue
                        previous = self.cache.get(request.identifier)
                        previous_bytes = previous.bytes if previous else 0
                        self.cache.put(request.identifier, cache)
                        token, details = sample_token(logits, request.options, request.generator)
                        request.output_ids.append(token)
                        request.output_count += 1
                        if token >= 3:
                            request.stream_text += request.decoder.decode(bytes([token - 3]), final=False)
                        visible, stopped = visible_text(request.stream_text, request.options.stop)
                        if request.state == "PREFILL":
                            request.transition("DECODING")
                        request.events.put_nowait(
                            {
                                "type": "token",
                                "id": request.identifier,
                                "token_id": token,
                                "token_label": self.tokenizer.token_label(token),
                                "position_id": len(request.input_ids) + len(request.output_ids) - 1,
                                "sequence": len(request.output_ids) - 1,
                                "text_delta": visible[len(request.emitted_text) :],
                                "elapsed_s": time.monotonic() - request.created,
                                "model_step_s": elapsed,
                                "batch_size": len(batch),
                                "timing_scope": "shared batch forward wall time; not isolated per-token GPU time",
                                "kv_cache_bytes": cache.bytes,
                                "kv_cache_growth_bytes": cache.bytes - previous_bytes,
                                **details,
                            }
                        )
                        request.emitted_text = visible
                        if token == self.tokenizer.tokenizer.eos_id:
                            self._finish(request, "COMPLETED", "eos")
                        elif stopped:
                            self._finish(request, "COMPLETED", "stop")
                        elif len(request.output_ids) >= request.options.max_new_tokens:
                            self._finish(request, "COMPLETED", "length")
                except Exception as exc:
                    for request in batch:
                        self._finish(request, "FAILED", "error", type(exc).__name__)
                finally:
                    # The idle worker frame must not retain the last completed
                    # batch's tensors after logical KV entries were released.
                    output = logits = cache = previous = None
            await asyncio.sleep(0)  # allow cancellation/new requests between model passes

    def get_metrics(self):
        return aggregate(
            self.sequences.requests.values(),
            self.cache.bytes,
            len(self.scheduler.pending),
            len(self.scheduler.active),
        )

    def health_check(self):
        return {
            "backend": "custom",
            "loaded": self.runner is not None,
            "closing": self.closing,
            "model_revision": self.model_revision,
            "educational": True,
            "capabilities": {
                "streaming": True,
                "token_probabilities": True,
                "kv_cache": True,
                "dynamic_batching": "equal-context-length groups",
                "paged_attention": False,
            },
        }
