"""Random tiny Qwen2 fixture: exercises real inference/training, NOT pretrained model quality."""

import asyncio
import json
from pathlib import Path
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace
from transformers import Qwen2Config, Qwen2ForCausalLM, PreTrainedTokenizerFast
from backend.app.core.config import settings
from backend.app.schemas.contracts import Generation, Message, TrainConfig
from llm.serving.engine import engine
from llm.benchmark.runner import benchmark


async def main():
    import torch

    torch.set_num_threads(2)
    torch.manual_seed(42)
    target = Path("artifacts/tiny-qwen-fixture")
    target.mkdir(parents=True, exist_ok=True)
    vocabulary = [
        "[PAD]",
        "[UNK]",
        "[EOS]",
        "user",
        "assistant",
        "system",
        "CAPA",
        "report",
        "missing",
        "review",
        "required",
        "synthetic",
        "document",
        "effectiveness",
        "check",
        "JSON",
        "true",
        "false",
        "input",
        "output",
    ]
    tokenizer = Tokenizer(WordLevel({s: i for i, s in enumerate(vocabulary)}, unk_token="[UNK]"))
    tokenizer.pre_tokenizer = Whitespace()
    fast = PreTrainedTokenizerFast(
        tokenizer_object=tokenizer, unk_token="[UNK]", pad_token="[PAD]", eos_token="[EOS]"
    )
    fast.chat_template = "{% for message in messages %}{{ message['role'] + ' ' + message['content'] + ' ' }}{% endfor %}{% if add_generation_prompt %}assistant {% endif %}"
    fast.model_input_names = ["input_ids", "attention_mask"]
    fast.save_pretrained(target)
    model = Qwen2ForCausalLM(
        Qwen2Config(
            vocab_size=len(vocabulary),
            hidden_size=32,
            intermediate_size=64,
            num_hidden_layers=2,
            num_attention_heads=2,
            num_key_value_heads=1,
            max_position_embeddings=512,
            pad_token_id=0,
            eos_token_id=2,
        )
    )
    model.save_pretrained(target, safe_serialization=True)
    settings.model_id = str(target)
    settings.allow_downloads = False
    engine.load(settings.model_id)
    result = []
    async for event in engine.stream(
        Generation(
            model=settings.model_id,
            messages=[Message(role="user", content="CAPA report")],
            temperature=0,
            max_tokens=8,
        )
    ):
        result.append(event)
    report = await benchmark({"concurrency": 1, "repeats": 3, "max_tokens": 8, "prompt": "CAPA report"})
    report["fixture_notice"] = (
        "Randomly initialized tiny Qwen2; performance does not represent Qwen2.5-0.5B or medical competence"
    )
    Path("artifacts/fixture-benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    engine.unload()
    from llm.training.train import train

    config = TrainConfig(
        dataset_id="fixture", method="lora", max_steps=2, max_seq_length=64, gradient_accumulation_steps=1
    ).model_dump()
    training = train(config, "datasets/synthetic/medical_device.jsonl", "fixture-smoke")
    training["fixture_notice"] = report["fixture_notice"]
    Path("artifacts/fixture-training.json").write_text(json.dumps(training, indent=2), encoding="utf-8")
    Path("artifacts/fixture-inference.json").write_text(
        json.dumps(
            {"status": "VERIFIED", "fixture_notice": report["fixture_notice"], "events": result}, indent=2
        ),
        encoding="utf-8",
    )
    print(json.dumps(training, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
