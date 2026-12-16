class LazyEngine:
    """Keep lightweight V1/API-only installations usable without importing PyTorch."""

    def __init__(self):
        self.instance = None

    @property
    def runner(self):
        return self.instance.runner if self.instance else None

    @property
    def model_revision(self):
        return self.instance.model_revision if self.instance else None

    @property
    def tokenizer(self):
        from llm.inference_engine.tokenizer_manager import TokenizerManager

        return self.instance.tokenizer if self.instance else TokenizerManager()

    async def load_model(self, *args, **kwargs):
        if self.instance is None:
            from llm.inference_engine import CustomInferenceEngine

            self.instance = CustomInferenceEngine()
        return await self.instance.load_model(*args, **kwargs)

    async def unload_model(self):
        if self.instance:
            await self.instance.unload_model()

    def submit(self, *args, **kwargs):
        if self.instance is None:
            from llm.inference_engine.exceptions import ModelUnavailableError

            raise ModelUnavailableError("Load an educational model first; install the optional CPU runtime")
        return self.instance.submit(*args, **kwargs)

    async def events(self, request):
        async for event in self.instance.events(request):
            yield event

    async def cancel_request(self, *args, **kwargs):
        if self.instance is None:
            from llm.inference_engine.exceptions import RequestNotFoundError

            raise RequestNotFoundError("Request not found")
        return await self.instance.cancel_request(*args, **kwargs)

    async def generate(self, *args, **kwargs):
        if self.instance is None:
            from llm.inference_engine.exceptions import ModelUnavailableError

            raise ModelUnavailableError("Load an educational model first")
        return await self.instance.generate(*args, **kwargs)

    def health_check(self):
        return (
            self.instance.health_check()
            if self.instance
            else {"backend": "custom", "loaded": False, "status": "NOT_INITIALIZED"}
        )

    def get_metrics(self):
        return (
            self.instance.get_metrics()
            if self.instance
            else {"request_states": {}, "kv_cache_bytes": 0, "queue_depth": 0, "active_requests": 0}
        )


custom_engine = LazyEngine()
engine_record_id = None
cleanup_tasks = set()
