import json
from pathlib import Path


def train(config, dataset_path, job_id):
    import torch
    from datasets import Dataset
    from transformers import AutoModelForCausalLM, AutoTokenizer, TrainerCallback, EarlyStoppingCallback
    from peft import LoraConfig
    from trl import SFTTrainer, SFTConfig, DPOTrainer, DPOConfig, GRPOTrainer, GRPOConfig
    from backend.app.core.config import settings

    method = config["method"]
    if method == "qlora" and not torch.cuda.is_available():
        return {"status": "SKIPPED", "reason": "QLoRA requires CUDA in this profile"}
    rows = [json.loads(line) for line in Path(dataset_path).read_text(encoding="utf-8").splitlines() if line]
    train_rows = [r for r in rows if r.get("metadata", {}).get("split") == "train"]
    val_rows = [r for r in rows if r.get("metadata", {}).get("split") == "validation"]
    if not train_rows or not val_rows:
        raise ValueError("Explicit document/template-separated train and validation splits required")
    groups = {}
    for split in ("train", "validation", "test"):
        subset = [r for r in rows if r.get("metadata", {}).get("split") == split]
        groups[split] = {
            "documents": {r.get("metadata", {}).get("document_id") for r in subset},
            "templates": {r.get("metadata", {}).get("template_id") for r in subset},
        }
        if None in groups[split]["documents"] or None in groups[split]["templates"]:
            raise ValueError("document_id and template_id are required")
    for left, right in [("train", "validation"), ("train", "test"), ("validation", "test")]:
        for group in ("documents", "templates"):
            if groups[left][group] & groups[right][group]:
                raise ValueError("Dataset split leakage: " + group)
    target = Path("artifacts/training") / job_id
    target.mkdir(parents=True, exist_ok=True)
    tokenizer = AutoTokenizer.from_pretrained(
        settings.model_id, trust_remote_code=False, local_files_only=not settings.allow_downloads
    )
    tokenizer.pad_token = tokenizer.eos_token
    opts = dict(trust_remote_code=False, use_safetensors=True, local_files_only=not settings.allow_downloads)
    if method == "qlora":
        from transformers import BitsAndBytesConfig

        opts["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.float16
        )
        opts["device_map"] = "auto"
    model = AutoModelForCausalLM.from_pretrained(settings.model_id, **opts)
    peft = (
        LoraConfig(
            r=config["lora_rank"],
            lora_alpha=config["lora_alpha"],
            lora_dropout=config["lora_dropout"],
            target_modules=["q_proj", "v_proj"],
            task_type="CAUSAL_LM",
        )
        if method in ("lora", "qlora", "dpo", "grpo")
        else None
    )

    class Logs(TrainerCallback):
        def on_log(self, args, state, control, logs=None, **kwargs):
            with (target / "metrics.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps({"step": state.global_step, **(logs or {})}) + "\n")

        def on_step_end(self, args, state, control, **kwargs):
            if (target / "STOP").exists():
                control.should_training_stop = True
                control.should_save = True

    common = dict(
        output_dir=str(target),
        learning_rate=config["learning_rate"],
        per_device_train_batch_size=config["batch_size"],
        gradient_accumulation_steps=config["gradient_accumulation_steps"],
        num_train_epochs=config["num_train_epochs"],
        max_steps=config["max_steps"],
        warmup_ratio=config["warmup_ratio"],
        weight_decay=config["weight_decay"],
        seed=config["random_seed"],
        logging_steps=1,
        save_steps=5,
        eval_steps=5,
        eval_strategy="steps",
        save_strategy="steps",
        load_best_model_at_end=True,
        report_to=[],
        use_cpu=not torch.cuda.is_available(),
    )
    strategy = config.get("distributed_strategy", "none")
    if strategy == "fsdp":
        common["fsdp"] = "full_shard auto_wrap"
        common["fsdp_config"] = {"transformer_layer_cls_to_wrap": ["Qwen2DecoderLayer"]}
    elif strategy == "deepspeed":
        common["deepspeed"] = {
            "zero_optimization": {"stage": 2},
            "train_micro_batch_size_per_gpu": config["batch_size"],
            "gradient_accumulation_steps": config["gradient_accumulation_steps"],
        }
    if method == "dpo":

        def preference(r):
            return {
                "prompt": r["instruction"] + "\n" + r["input"],
                "chosen": r["chosen"],
                "rejected": r["rejected"],
            }

        trainer = DPOTrainer(
            model=model,
            args=DPOConfig(**common, max_length=config["max_seq_length"]),
            processing_class=tokenizer,
            train_dataset=Dataset.from_list([preference(r) for r in train_rows]),
            eval_dataset=Dataset.from_list([preference(r) for r in val_rows]),
            peft_config=peft,
        )
    elif method == "grpo":
        from llm.training.reward_callback import make_reward

        def prompt(r):
            return {
                "prompt": r["instruction"] + "\n" + r["input"],
                "answer": r["output"],
                "evidence_json": json.dumps(r.get("metadata", {}).get("evidence", {}), ensure_ascii=False),
            }

        common["per_device_train_batch_size"] = 2
        common["eval_strategy"] = "no"
        common["load_best_model_at_end"] = False
        trainer = GRPOTrainer(
            model=model,
            args=GRPOConfig(**common, num_generations=2, max_completion_length=128, use_vllm=False),
            processing_class=tokenizer,
            train_dataset=Dataset.from_list([prompt(r) for r in train_rows]),
            reward_funcs=make_reward(target / "reward_breakdown.jsonl"),
            peft_config=peft,
        )
    else:

        def text(r):
            return {"text": tokenizer.apply_chat_template(r["messages"], tokenize=False)}

        trainer = SFTTrainer(
            model=model,
            args=SFTConfig(**common, max_seq_length=config["max_seq_length"], dataset_text_field="text"),
            processing_class=tokenizer,
            train_dataset=Dataset.from_list([text(r) for r in train_rows]),
            eval_dataset=Dataset.from_list([text(r) for r in val_rows]),
            peft_config=peft,
        )
        trainer.add_callback(EarlyStoppingCallback(early_stopping_patience=3))
    trainer.add_callback(Logs())
    checkpoint = config.get("resume_from_checkpoint")
    if checkpoint:
        resolved = Path(checkpoint).resolve()
        if not resolved.is_relative_to(target.resolve()) or not resolved.is_dir():
            raise ValueError("Checkpoint must belong to this job")
    result = trainer.train(resume_from_checkpoint=checkpoint or None)
    trainer.save_model(str(target / "final"))
    tokenizer.save_pretrained(str(target / "final"))
    return {
        "status": "COMPLETED",
        "metrics": result.metrics,
        "artifact": str(target / "final"),
        "method": method,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--job-id", default="manual")
    args = parser.parse_args()
    print(train(json.loads(Path(args.config).read_text()), args.dataset, args.job_id))
