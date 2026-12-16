import asyncio
import json
from pathlib import Path
from backend.app.core.config import settings
from backend.app.schemas.contracts import Generation, Message
from llm.serving.engine import engine
from llm.benchmark.runner import benchmark


async def main():
    import torch

    torch.set_num_threads(4)
    settings.model_id = "Qwen/Qwen2.5-0.5B-Instruct"
    settings.allow_downloads = True
    target = Path("artifacts/v2")
    target.mkdir(parents=True, exist_ok=True)
    try:
        await asyncio.to_thread(engine.load, settings.model_id, settings.model_revision)
        output = ""
        request = Generation(
            model=settings.model_id,
            messages=[
                Message(role="user", content="What does CAPA stand for? Answer in one short sentence.")
            ],
            temperature=0,
            max_tokens=32,
        )
        async for event in engine.stream(request):
            if event != "[DONE]":
                output += json.loads(event)["choices"][0].get("delta", {}).get("content", "")
        result = {
            "status": "VERIFIED",
            "mode": "real_pretrained_cpu_inference",
            "model": settings.model_id,
            "prompt": request.messages[0].content,
            "output": output,
            "medical_or_regulatory_validation": False,
        }
        (target / "pretrained-inference.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        measurements = await benchmark(
            {
                "concurrency": 1,
                "repeats": 3,
                "max_tokens": 16,
                "prompt": "What does CAPA stand for? Answer briefly.",
            }
        )
        (target / "pretrained-benchmark.json").write_text(
            json.dumps(measurements, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(json.dumps(result, ensure_ascii=False), flush=True)
    except Exception as exc:
        result = {"status": "BLOCKED", "reason": type(exc).__name__, "detail": str(exc)[:1000]}
        (target / "pretrained-inference.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps(result), flush=True)
    finally:
        engine.unload()


if __name__ == "__main__":
    asyncio.run(main())
