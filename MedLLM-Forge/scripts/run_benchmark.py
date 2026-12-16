import asyncio
import json
from pathlib import Path
from backend.app.core.config import settings
from llm.serving.engine import engine
from llm.benchmark.runner import benchmark

engine.load(settings.model_id, settings.model_revision)
result = asyncio.run(benchmark({"concurrency": 1, "repeats": 3, "max_tokens": 16}))
Path("artifacts/benchmark.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
)
print(json.dumps(result, indent=2, ensure_ascii=False))
