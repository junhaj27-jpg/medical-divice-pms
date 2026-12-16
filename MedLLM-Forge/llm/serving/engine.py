import asyncio
import threading
import time
import uuid
import json
from backend.app.core.config import settings
from backend.app.services.tracing import stage, propagation_headers


class Engine:
    def __init__(self):
        self.model = None
        self.tokenizer = None
        self.lock = threading.Lock()
        self.loaded_id = None

    def load(self, repository, revision="main"):
        if repository != settings.model_id:
            raise ValueError("Configured serving model mismatch")
        if settings.model_backend == "vllm":
            import httpx

            with httpx.Client(timeout=10) as client:
                response = client.get(
                    settings.vllm_url + "/v1/models",
                    headers={"Authorization": "Bearer " + settings.vllm_api_key, **propagation_headers()},
                )
                response.raise_for_status()
                if repository not in [m["id"] for m in response.json()["data"]]:
                    raise ValueError("Model unavailable on server")
            self.loaded_id = repository
            return
        from transformers import AutoTokenizer, AutoModelForCausalLM

        with self.lock:
            if self.model is not None:
                if self.loaded_id == repository:
                    return
                raise ValueError("Unload current model first")
            opts = dict(
                revision=revision, trust_remote_code=False, local_files_only=not settings.allow_downloads
            )
            tokenizer = AutoTokenizer.from_pretrained(repository, **opts)
            model = AutoModelForCausalLM.from_pretrained(
                repository, use_safetensors=True, torch_dtype="float32", **opts
            )
            model.eval()
            self.tokenizer, self.model, self.loaded_id = tokenizer, model, repository

    def unload(self):
        with self.lock:
            self.model = self.tokenizer = self.loaded_id = None

    async def stream(self, request):
        if request.model != self.loaded_id:
            raise ValueError("Requested model is not loaded")
        if settings.model_backend == "vllm":
            import httpx

            async with httpx.AsyncClient(timeout=settings.request_timeout) as client:
                async with client.stream(
                    "POST",
                    settings.vllm_url + "/v1/chat/completions",
                    json={**request.model_dump(exclude={"prompt_id", "prompt_version", "prompt_variables"}), "stream": True},
                    headers={"Authorization": "Bearer " + settings.vllm_api_key, **propagation_headers()},
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            yield line[6:]
            return
        from transformers import TextIteratorStreamer, StoppingCriteria, StoppingCriteriaList

        stop = threading.Event()

        class Cancel(StoppingCriteria):
            def __call__(self, *args, **kwargs):
                return stop.is_set()

        # One CPU generation at a time; lock held until cancellation has stopped the worker.
        acquired = await asyncio.to_thread(self.lock.acquire, True, 0.01)
        if not acquired:
            raise RuntimeError("Model busy")
        worker = None
        errors = []
        try:
            tokenizer, model = self.tokenizer, self.model
            if model is None:
                raise ValueError("Model unloaded")
            with stage("prompt.build_and_tokenization"):
                text = tokenizer.apply_chat_template(
                    [m.model_dump() for m in request.messages], tokenize=False, add_generation_prompt=True
                )
                inputs = tokenizer(text, return_tensors="pt", return_token_type_ids=False)
            if inputs.input_ids.shape[1] + request.max_tokens > 4096:
                raise ValueError("Context exceeds configured CPU limit")
            streamer = TextIteratorStreamer(
                tokenizer, skip_prompt=True, skip_special_tokens=True, timeout=0.25
            )
            kwargs = dict(
                **inputs,
                streamer=streamer,
                max_new_tokens=request.max_tokens,
                do_sample=request.temperature > 0,
                repetition_penalty=request.repetition_penalty,
                stopping_criteria=StoppingCriteriaList([Cancel()]),
                pad_token_id=tokenizer.eos_token_id,
            )
            if request.temperature > 0:
                kwargs.update(temperature=request.temperature, top_p=request.top_p, top_k=request.top_k)

            def generate():
                try:
                    import torch

                    with torch.inference_mode():
                        model.generate(**kwargs)
                except Exception as exc:
                    errors.append(exc)
                finally:
                    streamer.end()

            worker = threading.Thread(target=generate, daemon=True)
            worker.start()
            started = time.perf_counter()
            identifier = "chatcmpl-" + uuid.uuid4().hex
            sentinel = object()

            def get_next():
                import queue

                try:
                    return next(streamer)
                except StopIteration:
                    return sentinel
                except queue.Empty:
                    return None

            while True:
                if time.perf_counter() - started > settings.request_timeout:
                    raise TimeoutError("Inference timeout")
                item = await asyncio.to_thread(get_next)
                if item is sentinel:
                    break
                if item is not None:
                    yield json.dumps(
                        {
                            "id": identifier,
                            "object": "chat.completion.chunk",
                            "model": request.model,
                            "choices": [{"index": 0, "delta": {"content": item}, "finish_reason": None}],
                        }
                    )
            if errors:
                raise errors[0]
            yield json.dumps(
                {
                    "id": identifier,
                    "object": "chat.completion.chunk",
                    "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                }
            )
            yield "[DONE]"
        finally:
            stop.set()
            if worker:
                await asyncio.to_thread(worker.join)
            self.lock.release()


engine = Engine()
