"""Common interface with honest capability boundaries for each backend."""

from typing import Protocol, AsyncIterator


class InferenceBackend(Protocol):
    async def load_model(self, *args, **kwargs): ...
    async def unload_model(self): ...
    async def generate(self, owner, prompt, options=None): ...
    def stream_generate(self, owner, prompt, options=None) -> AsyncIterator[dict]: ...
    async def cancel_request(self, identifier, owner): ...
    def get_metrics(self) -> dict: ...
    def health_check(self) -> dict: ...


class ExistingServingBackend:
    """Adapter around the real V1 Transformers/vLLM transport, not a second engine."""

    def __init__(self, kind, legacy=None):
        if kind not in ("transformers", "vllm"):
            raise ValueError("Unsupported existing serving backend")
        from llm.serving.engine import engine

        self.kind, self.legacy = kind, legacy or engine
        self.active, self.completed = {}, 0

    async def load_model(self, repository, revision="main"):
        import asyncio
        from backend.app.core.config import settings

        if settings.model_backend != self.kind:
            raise ValueError("Configured V1 serving transport differs; run backends in separate processes")
        await asyncio.to_thread(self.legacy.load, repository, revision)
        return self.health_check()

    async def unload_model(self):
        import asyncio

        for row in list(self.active.values()):
            row["task"].cancel()
        if self.active:
            await asyncio.gather(*(row["task"] for row in list(self.active.values())), return_exceptions=True)
        await asyncio.to_thread(self.legacy.unload)

    async def stream_generate(self, owner, prompt, options=None):
        import asyncio
        import json
        import time
        import uuid
        from contextlib import aclosing
        from backend.app.schemas.contracts import Generation, Message
        from .request import GenerationOptions

        options = options or GenerationOptions()
        options.validate()
        if options.stop:
            raise ValueError("Stop-sequence support is not exposed by the existing V1 transport")
        if not self.legacy.loaded_id:
            raise ValueError("Load the configured real model first")
        identifier, start = uuid.uuid4().hex, time.monotonic()
        self.active[identifier] = {"owner": owner, "task": asyncio.current_task()}
        payload = Generation(
            model=self.legacy.loaded_id,
            messages=[Message(role="user", content=prompt)],
            temperature=options.temperature,
            top_p=options.top_p,
            top_k=options.top_k,
            max_tokens=min(options.max_new_tokens, 512),
            stream=True,
        )
        text, state, error = "", "COMPLETED", None
        try:
            async with asyncio.timeout(options.timeout_seconds):
                async with aclosing(self.legacy.stream(payload)) as events:
                    async for frame in events:
                        if frame == "[DONE]":
                            continue
                        value = json.loads(frame)
                        if "error" in value:
                            raise RuntimeError("Serving backend returned an error")
                        delta = value["choices"][0].get("delta", {}).get("content", "")
                        text += delta
                        yield {
                            "type": "chunk",
                            "id": identifier,
                            "text_delta": delta,
                            "elapsed_s": time.monotonic() - start,
                            "token_id": None,
                            "probability": None,
                            "timing_scope": "transport chunk arrival",
                        }
        except asyncio.CancelledError:
            state = "CANCELLED"
        except TimeoutError:
            state = "TIMEOUT"
        except Exception as exc:
            state, error = "FAILED", type(exc).__name__
        finally:
            self.active.pop(identifier, None)
            self.completed += 1
        yield {
            "type": "done",
            "id": identifier,
            "state": state,
            "text": text,
            "elapsed_s": time.monotonic() - start,
            "output_tokens": None,
            "error": error,
        }

    async def generate(self, owner, prompt, options=None):
        events = [row async for row in self.stream_generate(owner, prompt, options)]
        return {**events[-1], "chunks": events[:-1]}

    async def cancel_request(self, identifier, owner):
        from .exceptions import RequestNotFoundError

        row = self.active.get(identifier)
        if not row or row["owner"] != owner:
            raise RequestNotFoundError("Request not found")
        row["task"].cancel()
        return {"id": identifier, "cancellation_requested": True}

    def get_metrics(self):
        return {
            "active": len(self.active),
            "finished_streams": self.completed,
            "kv_cache_bytes": None,
            "token_probabilities": None,
        }

    def health_check(self):
        return {
            "backend": self.kind,
            "loaded": self.legacy.loaded_id is not None,
            "capabilities": {
                "streaming": True,
                "token_probabilities": False,
                "internal_kv_metrics": False,
                "batching": "backend managed",
            },
        }
